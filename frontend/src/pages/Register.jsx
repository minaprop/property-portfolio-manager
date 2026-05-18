import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function Register() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [email,setEmail]=useState('');
  const [password,setPassword]=useState('');
  const [err,setErr]=useState('');

  async function submit(e){
    e.preventDefault();
    try { await register(email,password); nav('/app'); }
    catch(e){ setErr(e.message); }
  }

  return (
    <div className="min-h-screen bg-gray-100 flex items-center justify-center p-6">
      <div className="w-full max-w-md bg-white rounded-xl shadow-sm border p-6">
        <div className="text-xl font-bold">Portfolio Manager</div>
        <div className="text-sm text-gray-500 mt-1">Create account</div>

        <form onSubmit={submit} className="mt-6 space-y-3">
          <input className="w-full border rounded-lg px-3 py-2" placeholder="Email" value={email} onChange={e=>setEmail(e.target.value)} />
          <input className="w-full border rounded-lg px-3 py-2" type="password" placeholder="Password (min 8)" value={password} onChange={e=>setPassword(e.target.value)} />
          {err && <div className="text-sm text-red-600">{err}</div>}
          <button className="w-full bg-blue-600 hover:bg-blue-700 text-white rounded-lg py-2">Register</button>
        </form>

        <div className="text-sm text-gray-600 mt-4">
          Already have an account? <Link className="text-blue-600 hover:underline" to="/login">Sign in</Link>
        </div>
      </div>
    </div>
  );
}
