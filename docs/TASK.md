# ACTIVE TASK — OWNER AUTHORIZED

Owner instruction: complete the WEB Auth/Security area at code + automated-verification level, using one non-main branch per coherent task and merging each branch into `main` after its automated gates pass.

## Scope

Finish the current Auth/Security checklist items without waiting for manual owner testing between batches:

- complete `AUTH-008` granular ADMIN permission identity/navigation parity;
- implement production-oriented OWNER verified-email + password auth foundations (`AUTH-003`, `AUTH-004`);
- implement ADMIN pending/invitation/approval/activation flow (`AUTH-005`, `AUTH-006`, `AUTH-007`);
- complete sensitive-action re-auth coverage (`AUTH-010`) for high-risk Web control-plane mutations;
- close customer Telegram passwordless identity code/checklist coverage (`AUTH-011`) without performing live provider mutations;
- implement provider-neutral password-reset code/automated tests required by the production auth contract;
- keep documentation/checklist synchronized with actual merged evidence.

## Execution rules

- Every coherent task starts from latest `main` on its own non-main branch.
- Automated tests/CI first; merge the branch into `main` automatically only after relevant gates PASS.
- PR is not required.
- Manual owner verification is deferred until the final Auth checkpoint. Collect only the genuinely non-automatable checks there.
- Do not use real production secrets in code/tests/docs.
- Do not deploy, run production migrations, mutate VPS/runtime, perform live email/Telegram/provider actions, tag/release, force-push, or rewrite history without separate explicit owner authorization.
- Preserve parked Payment/Rental/Source payment work and unrelated domains.

## Completion boundary

The task is complete when all Auth checklist items above are implemented and automatically verified as far as repository tooling allows, permanent docs reflect the final state, the final manual-owner verification list is documented in chat/checkpoint, and this temporary `docs/TASK.md` is removed in the final Auth branch before merge.
