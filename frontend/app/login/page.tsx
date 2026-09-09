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
        router.replace("/");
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
      router.replace("/");
    }
    catch(e){setError(e instanceof Error?e.message:"Login gagal.");}
    finally{setLoading(false);}
  }

  return <main className="loginShell">
    <form className="loginCard" onSubmit={submit}>
      <p className="brand">VIRALINMAS</p>
      <h1>Management Login</h1>
      <p className="subtitle">Internal Management Platform · Web 1.0A</p>

      <label>Username</label>
      <input value={username} onChange={e=>setUsername(e.target.value)} autoComplete="username" required/>

      <label>Password</label>
      <input type="password" value={password} onChange={e=>setPassword(e.target.value)} autoComplete="current-password" required/>

      {error&&<p className="errorText">{error}</p>}
      <button disabled={loading}>{loading?"Memproses...":"Login"}</button>
    </form>
  </main>;
}