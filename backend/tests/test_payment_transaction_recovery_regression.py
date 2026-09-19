"""Recovery-to-worker regressions. All Telegram and database effects are fake."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from app.services import payment_transaction_worker_service as service


class RecoveryDb:
    def __init__(self, action, tx):
        self.action, self.tx = action, tx
        self.flushes = 0
        self.commits = 0
        self.added = []

    def scalar(self, query):
        entity = query.column_descriptions[0]["entity"]
        return self.action if entity is service.TelegramAction else self.tx

    def get(self, entity, identity):
        return self.action if entity is service.TelegramAction else self.tx

    def flush(self):
        self.flushes += 1

    def commit(self):
        self.commits += 1

    def rollback(self):
        pass

    def add(self, value):
        self.added.append(value)


class TestTransactionRecoveryRegression(unittest.TestCase):
    def setUp(self):
        self.tx = SimpleNamespace(
            id=10, user_id=123, transaction_code="TRX-10",
            status="processing", package_type="single",
        )
        self.action = SimpleNamespace(
            id=99, user_id=123, created_by=7, bot_key="payment",
            action_type="payment_transaction_approve", status="failed",
            attempt_count=1, result={"ambiguous_delivery": True},
            payload={
                "contract_version": 2, "transaction_id": 10,
                "transaction_code": "TRX-10", "decision": "approve",
                "environment": "production", "execution_enabled": True,
                "worker_ready": True, "package_ids": [5],
                "delivery_started_at": "2026-09-10T10:00:00+00:00",
            },
        )
        self.db = RecoveryDb(self.action, self.tx)
        self.bundle = service.TransactionBundle(
            transaction=self.tx, items=[SimpleNamespace(package_id=5)], packages=[],
        )

    def recover(self, resolution="DELIVERED", **kwargs):
        identity = {"telegram_message_id": 456, "telegram_chat_id": 123}
        identity.update(kwargs)
        return service.recover_ambiguous_transaction_action(
            self.db, action_id=99, recovered_by=7, resolution=resolution,
            reason="Owner memverifikasi pesan", **identity,
        )

    def reject_fixture(self):
        self.action.action_type = "payment_transaction_reject"
        self.action.payload.update(decision="reject", decision_finalized=True, promo_released=True)
        self.tx.status = "rejected"

    def test_not_delivered_restores_pending_and_worker_can_claim_transaction(self):
        self.recover("NOT_DELIVERED")
        self.assertEqual(self.tx.status, "pending")
        self.assertEqual(self.action.attempt_count, 1)
        with patch.object(service, "load_transaction_bundle", return_value=self.bundle):
            service._claim_transaction_processing(self.db, self.action)
        self.assertEqual(self.tx.status, "processing")

    def test_not_delivered_worker_sends_once_and_finalizes(self):
        self.recover("NOT_DELIVERED")
        service.claim_next_production_transaction_action(self.db, worker_name="test")
        client = Mock()
        client.send_message.return_value = {"message_id": 789, "chat": {"id": 123}}
        with patch.object(service, "load_transaction_bundle", return_value=self.bundle), \
             patch.object(service, "_prepare_approval_access", return_value=("Test access", [])), \
             patch.object(service, "consume_transaction_promo", return_value=True), \
             patch.object(service, "grant_transaction_entitlements", return_value=[]):
            service.execute_approval_action(self.db, action_id=99, worker_name="test", client=client)
        client.send_message.assert_called_once_with(chat_id=123, text="Test access")
        self.assertEqual(self.tx.status, "approved")
        self.assertEqual(self.action.status, "completed")

    def test_delivered_at_cap_consumes_finalization_permission_without_increment(self):
        self.action.attempt_count = service.MAX_TELEGRAM_ACTION_ATTEMPTS
        self.recover()
        service.claim_next_production_transaction_action(self.db, worker_name="test")
        self.assertEqual(self.action.attempt_count, service.MAX_TELEGRAM_ACTION_ATTEMPTS)
        self.assertNotIn("manual_finalization_pending", self.action.payload)
        self.assertEqual(self.action.status, "processing")

    def test_delivered_approval_finalizes_without_any_client_call(self):
        self.action.attempt_count = service.MAX_TELEGRAM_ACTION_ATTEMPTS
        self.recover()
        service.claim_next_production_transaction_action(self.db, worker_name="test")
        client = Mock()
        with patch.object(service, "load_transaction_bundle", return_value=self.bundle), \
             patch.object(service, "consume_transaction_promo", return_value=True), \
             patch.object(service, "grant_transaction_entitlements", return_value=[]):
            service.execute_approval_action(self.db, action_id=99, worker_name="test", client=client)
        self.assertEqual(client.mock_calls, [])
        self.assertEqual(self.tx.status, "approved")
        self.assertEqual(self.action.status, "completed")

    def test_wrong_chat_is_rejected_without_mutation(self):
        before = deepcopy(self.action.__dict__)
        with self.assertRaisesRegex(service.PaymentTransactionWorkerError, "penerima"):
            self.recover(telegram_chat_id=999)
        self.assertEqual(self.action.__dict__, before)
        self.assertEqual(self.db.flushes, 0)
        self.assertEqual(self.tx.status, "processing")

    def test_action_recipient_must_match_transaction(self):
        self.tx.user_id = 999
        with self.assertRaisesRegex(service.PaymentTransactionWorkerError, "user_id"):
            self.recover()

    def test_transaction_code_mismatch_is_rejected(self):
        self.tx.transaction_code = "OTHER"
        with self.assertRaisesRegex(service.PaymentTransactionWorkerError, "Transaction code"):
            self.recover()

    def test_completed_transaction_cannot_be_reopened(self):
        self.tx.status = "approved"
        with self.assertRaises(service.PaymentTransactionWorkerError):
            self.recover("NOT_DELIVERED")
        self.assertEqual(self.tx.status, "approved")

    def test_missing_transaction_is_rejected(self):
        self.db.tx = None
        with self.assertRaisesRegex(service.PaymentTransactionWorkerError, "Transaksi tidak"):
            self.recover()

    def test_existing_checkpoint_cannot_be_erased(self):
        self.action.payload["delivery_checkpoint"] = {"message_id": 456, "chat_id": 123}
        with self.assertRaisesRegex(service.PaymentTransactionWorkerError, "checkpoint"):
            self.recover("NOT_DELIVERED")
        self.assertIn("delivery_checkpoint", self.action.payload)

    def test_not_delivered_cap_never_resets_transaction(self):
        self.action.attempt_count = service.MAX_TELEGRAM_ACTION_ATTEMPTS
        with self.assertRaisesRegex(service.PaymentTransactionWorkerError, "Retry limit"):
            self.recover("NOT_DELIVERED")
        self.assertEqual(self.tx.status, "processing")
        self.assertEqual(self.action.status, "failed")

    def test_repeated_recovery_is_rejected(self):
        self.recover()
        with self.assertRaises(service.PaymentTransactionWorkerError):
            self.recover()
        self.assertEqual(len(self.action.payload["manual_recovery_history"]), 1)

    def test_rejection_not_delivered_preserves_finalized_decision(self):
        self.reject_fixture()
        self.recover("NOT_DELIVERED")
        self.assertEqual(self.tx.status, "rejected")
        self.assertTrue(self.action.payload["decision_finalized"])
        self.assertTrue(self.action.payload["promo_released"])

    def test_rejection_releases_promo_at_most_once_per_decision(self):
        """Shared rule dengan payment-bot 682dfb0 (pelepasan quota mentah
        tidak idempotent).

        WEB memakai checkpoint durable yang lebih kuat daripada
        `transaction_code`: status transaksi berpindah `pending` ->
        `rejected` di bawah row lock, dan action menyimpan
        `decision_finalized`. Karena itu legacy transaction tanpa
        `transaction_code` tetap aman: release dipanggil tepat satu kali
        per keputusan dan replay tidak pernah melepas lagi.
        """
        self.action.action_type = "payment_transaction_reject"
        self.action.payload.update(decision="reject")
        self.action.payload.pop("decision_finalized", None)
        self.action.payload.pop("promo_released", None)
        self.tx.status = "pending"
        self.tx.transaction_code = None
        self.tx.promo_used = "HEMAT"

        with patch.object(service, "load_transaction_bundle", return_value=self.bundle), \
             patch.object(service, "release_transaction_promo", return_value=True) as release:
            service._finalize_rejection_decision(self.db, action=self.action)
            service._finalize_rejection_decision(self.db, action=self.action)

        release.assert_called_once()
        self.assertEqual(self.tx.status, "rejected")
        self.assertTrue(self.action.payload["decision_finalized"])

    def test_rejection_without_checkpoint_releases_promo(self):
        self.action.action_type = "payment_transaction_reject"
        self.action.payload.update(decision="reject")
        self.action.payload.pop("decision_finalized", None)
        self.tx.status = "pending"

        with patch.object(service, "load_transaction_bundle", return_value=self.bundle), \
             patch.object(service, "release_transaction_promo", return_value=True) as release:
            service._finalize_rejection_decision(self.db, action=self.action)

        release.assert_called_once()
        self.assertTrue(self.action.payload["promo_released"])

    def test_rejection_delivered_finishes_without_client_or_promo_repeat(self):
        self.reject_fixture()
        self.recover()
        service.claim_next_production_transaction_action(self.db, worker_name="test")
        client = Mock()
        with patch.object(service, "load_transaction_bundle", return_value=self.bundle), \
             patch.object(service, "release_transaction_promo") as release:
            service.execute_rejection_action(self.db, action_id=99, worker_name="test", client=client)
        release.assert_not_called()
        self.assertEqual(client.mock_calls, [])
        self.assertEqual(self.action.status, "completed")

    def test_recovery_does_not_commit_before_api_audit(self):
        self.recover("NOT_DELIVERED")
        self.assertEqual(self.db.commits, 0)
        self.assertEqual(self.db.flushes, 1)
        history = self.action.payload["manual_recovery_history"][-1]
        self.assertEqual(history["previous_transaction_status"], "processing")
        self.assertEqual(history["new_transaction_status"], "pending")

    def test_finalizer_rejects_changed_snapshot_after_manual_checkpoint(self):
        self.recover()
        service.claim_next_production_transaction_action(self.db, worker_name="test")
        self.action.payload["package_ids"] = [999]
        with patch.object(service, "load_transaction_bundle", return_value=self.bundle):
            with self.assertRaises(service.PaymentTransactionWorkerError):
                service.finalize_approval(self.db, action_id=99, worker_name="test")
        self.assertEqual(self.tx.status, "processing")

    def test_claim_rejects_corrupt_manual_checkpoint(self):
        self.recover()
        self.action.payload["delivery_checkpoint"]["chat_id"] = 999
        with self.assertRaises(service.PaymentTransactionWorkerSafetyError):
            service.claim_next_production_transaction_action(self.db, worker_name="test")
        self.assertEqual(self.action.status, "planned")
