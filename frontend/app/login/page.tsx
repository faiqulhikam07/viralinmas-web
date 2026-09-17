"use client";

import {FormEvent, useState, useEffect} from "react";
import {useRouter} from "next/navigation";
import { login, getMe } from "@/lib/api";

export default function LoginPage(){
  const router=useRouter();
  const [username,setUsername]=useState("");
  const [password,setPassword]=useState("");
  const [error,setError]=useState("");
  const [loading,setLoading]=useState(false);
  // If already logged in, redirect to dashboard
  useEffect(() => {
    getMe()
      .then(() => {
        router.replace("/admin");
      })
      .catch(() => {
        // stay on login page
      });
  }, [router]);

  async function submit(e:FormEvent){
    e.preventDefault(); setError(""); setLoading(true);
    try {
      await login(username, password);
      // Ensure session is recognized
      await getMe();
      // clear credentials
      setUsername("");
      setPassword("");
      router.replace("/admin");
    }
    catch(e){setError(e instanceof Error?e.message:"Login gagal.");}
    finally{setLoading(false);}
  }

  return <main className="loginShell">
    <form className="loginCard" onSubmit={submit} aria-labelledby="loginTitle">
      <div className="loginBrand">
        <span className="loginBrandMark" aria-hidden="true">V</span>
        <div>
          <strong>VIRALINMAS</strong>
          <span>Owner Control Panel</span>
        </div>
      </div>

      <h1 id="loginTitle">Management Login</h1>
      <p className="subtitle">Internal Management Platform · Web 1.0A</p>

      {error && <div className="errorBox" role="alert">{error}</div>}

      <label htmlFor="loginUsername">Username</label>
      <input
        id="loginUsername"
        name="username"
        value={username}
        onChange={e=>setUsername(e.target.value)}
        autoComplete="username"
        aria-invalid={error ? true : undefined}
        autoFocus
        required
      />

      <label htmlFor="loginPassword">Password</label>
      <input
        id="loginPassword"
        name="password"
        type="password"
        value={password}
        onChange={e=>setPassword(e.target.value)}
        autoComplete="current-password"
        aria-invalid={error ? true : undefined}
        required
      />

      <button type="submit" disabled={loading}>
        {loading && <span aria-hidden="true" className="spinner" />}
        {loading ? "Memproses..." : "Login"}
      </button>

      <p className="loginMeta">Akses terbatas untuk operator internal.</p>
    </form>
  </main>;
}
