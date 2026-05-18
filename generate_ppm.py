import os, json, textwrap, pathlib

ROOT = pathlib.Path("property-portfolio-manager")

FILES = {}

def add(path, content):
    FILES[path] = content

# ---------------- BACKEND ----------------
add("backend/package.json", json.dumps({
  "name": "ppm-backend",
  "version": "0.1.0",
  "private": True,
  "type": "module",
  "scripts": {
    "dev": "node src/server.js",
    "start": "node src/server.js",
    "db:setup": "node src/db/setup.js"
  },
  "dependencies": {
    "bcrypt": "^5.1.1",
    "connect-pg-simple": "^9.0.1",
    "cors": "^2.8.5",
    "dotenv": "^16.4.5",
    "express": "^4.19.2",
    "express-rate-limit": "^7.4.0",
    "express-session": "^1.18.0",
    "helmet": "^7.1.0",
    "intuit-oauth": "^4.0.0",
    "pg": "^8.12.0",
    "zod": "^3.23.8"
  }
}, indent=2))

add("backend/.env.example", textwrap.dedent("""\
PORT=8080
NODE_ENV=development
APP_ORIGIN=http://localhost:5173

DATABASE_URL=postgres://postgres:postgres@localhost:5432/ppm
SESSION_SECRET=replace_with_long_random

# 32 bytes base64. Generate:
# node -e "console.log(require('crypto').randomBytes(32).toString('base64'))"
TOKEN_ENCRYPTION_KEY_BASE64=replace_with_base64_32_bytes

# Single-workspace mode: you + brother share one workspace
SINGLE_WORKSPACE=1
SINGLE_WORKSPACE_NAME=Mina Portfolio

QBO_CLIENT_ID=
QBO_CLIENT_SECRET=
QBO_REDIRECT_URI=http://localhost:8080/qbo/auth/callback
QBO_ENVIRONMENT=sandbox
QBO_MINOR_VERSION=75
"""))

add("backend/docker-compose.yml", textwrap.dedent("""\
version: '3.9'
services:
  db:
    image: postgres:16
    environment:
      POSTGRES_PASSWORD: postgres
      POSTGRES_USER: postgres
      POSTGRES_DB: ppm
    ports:
      - "5432:5432"
    volumes:
      - ppm_pg:/var/lib/postgresql/data
volumes:
  ppm_pg:
"""))

add("backend/sql/schema.sql", textwrap.dedent("""\
create extension if not exists pgcrypto;

create table if not exists users (
  id uuid primary key default gen_random_uuid(),
  email text unique not null,
  password_hash text not null,
  created_at timestamptz not null default now()
);

create table if not exists workspaces (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  created_at timestamptz not null default now()
);

create table if not exists workspace_members (
  workspace_id uuid references workspaces(id) on delete cascade,
  user_id uuid references users(id) on delete cascade,
  role text not null default 'admin',
  primary key (workspace_id, user_id)
);

create table if not exists properties (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid references workspaces(id) on delete cascade,
  name text not null,
  address text,
  created_at timestamptz not null default now()
);

create table if not exists property_units (
  id uuid primary key default gen_random_uuid(),
  property_id uuid not null references properties(id) on delete cascade,
  unit_label text not null,
  created_at timestamptz not null default now(),
  unique(property_id, unit_label)
);

create table if not exists qbo_connections (
  workspace_id uuid primary key references workspaces(id) on delete cascade,
  realm_id text not null,
  refresh_token_encrypted text not null,
  token_updated_at timestamptz not null default now(),
  connected_by_user_id uuid references users(id)
);

create table if not exists qbo_property_map (
  property_id uuid primary key references properties(id) on delete cascade,
  qbo_location_id text not null,
  qbo_bank_account_id text not null,
  qbo_unit_account_suffix text not null,
  updated_at timestamptz not null default now()
);

create table if not exists workspace_settings (
  workspace_id uuid not null references workspaces(id) on delete cascade,
  key text not null,
  value text not null,
  updated_at timestamptz not null default now(),
  primary key (workspace_id, key)
);

create table if not exists qbo_unit_income_map (
  workspace_id uuid not null references workspaces(id) on delete cascade,
  property_id uuid not null references properties(id) on delete cascade,
  unit_label text not null,
  qbo_income_account_id text not null,
  updated_at timestamptz not null default now(),
  primary key (workspace_id, property_id, unit_label)
);

create table if not exists idempotency_keys (
  workspace_id uuid references workspaces(id) on delete cascade,
  idempotency_key text not null,
  qbo_entity text not null,
  qbo_entity_id text not null,
  created_at timestamptz not null default now(),
  primary key (workspace_id, idempotency_key)
);

create table if not exists rent_payments (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid references workspaces(id) on delete cascade,
  property_id uuid references properties(id) on delete cascade,
  unit_label text not null,
  received_date date not null,
  amount numeric(12,2) not null,
  memo text,
  qbo_deposit_id text,
  created_by_user_id uuid references users(id),
  created_at timestamptz not null default now()
);
"""))

add("backend/src/db/pool.js", textwrap.dedent("""\
import pg from 'pg';
const { Pool } = pg;

export const pool = new Pool({
  connectionString: process.env.DATABASE_URL
});
"""))

add("backend/src/db/setup.js", textwrap.dedent("""\
import 'dotenv/config';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { pool } from './pool.js';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

async function main() {
  const schemaPath = path.resolve(__dirname, '../../sql/schema.sql');
  const sql = fs.readFileSync(schemaPath, 'utf8');
  await pool.query(sql);
  console.log('DB schema applied');
  await pool.end();
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
"""))

add("backend/src/auth/password.js", textwrap.dedent("""\
import bcrypt from 'bcrypt';

export async function hashPassword(password) {
  return bcrypt.hash(password, 12);
}
export async function verifyPassword(password, hash) {
  return bcrypt.compare(password, hash);
}
"""))

add("backend/src/auth/middleware.js", textwrap.dedent("""\
export function requireAuth(req, res, next) {
  if (!req.session?.userId) return res.status(401).json({ error: 'unauthorized' });
  next();
}
export function requireWorkspace(req, res, next) {
  if (!req.session?.workspaceId) return res.status(400).json({ error: 'workspace not set' });
  next();
}
"""))

add("backend/src/server.js", textwrap.dedent("""\
import 'dotenv/config';
import express from 'express';
import cors from 'cors';
import helmet from 'helmet';
import session from 'express-session';
import rateLimit from 'express-rate-limit';
import pgSessionFactory from 'connect-pg-simple';

import { pool } from './db/pool.js';
import authRoutes from './routes/auth.js';
import propertiesRoutes from './routes/properties.js';
import reportsRoutes from './routes/reports.js';

const app = express();
app.use(helmet());
app.use(express.json());

const origin = process.env.APP_ORIGIN || 'http://localhost:5173';
app.use(cors({ origin, credentials: true }));

app.use(rateLimit({ windowMs: 15 * 60 * 1000, max: 500 }));

const PgSession = pgSessionFactory(session);
const isProd = process.env.NODE_ENV === 'production';
app.set('trust proxy', 1);

app.use(session({
  store: new PgSession({ pool, tableName: 'session' }),
  secret: process.env.SESSION_SECRET || 'dev-secret',
  resave: false,
  saveUninitialized: false,
  cookie: {
    httpOnly: true,
    secure: isProd,
    sameSite: isProd ? 'none' : 'lax',
    maxAge: 7 * 24 * 60 * 60 * 1000
  }
}));

app.use('/auth', authRoutes);
app.use('/properties', propertiesRoutes);
app.use('/reports', reportsRoutes);

app.get('/me', (req, res) => {
  if (!req.session?.userId) return res.status(401).json({ error: 'unauthorized' });
  res.json({ user: { id: req.session.userId, email: req.session.email } });
});

app.get('/health', (_req, res) => res.json({ ok: true }));

const port = process.env.PORT || 8080;
app.listen(port, () => console.log(`Backend listening on ${port}`));
"""))

add("backend/src/routes/auth.js", textwrap.dedent("""\
import { Router } from 'express';
import { z } from 'zod';
import { hashPassword, verifyPassword } from '../auth/password.js';
import { pool } from '../db/pool.js';

const router = Router();

const credSchema = z.object({
  email: z.string().email(),
  password: z.string().min(8)
});

async function getOrCreateWorkspace() {
  const name = process.env.SINGLE_WORKSPACE_NAME || 'Mina Portfolio';
  const r = await pool.query('select id,name from workspaces order by created_at asc limit 1');
  if (r.rows[0]) return r.rows[0];
  const c = await pool.query('insert into workspaces(name) values($1) returning id,name', [name]);
  return c.rows[0];
}

router.post('/register', async (req, res) => {
  const parsed = credSchema.safeParse(req.body);
  if (!parsed.success) return res.status(400).json({ error: 'invalid input' });

  const { email, password } = parsed.data;

  const existing = await pool.query('select id from users where email=$1', [email]);
  if (existing.rows[0]) return res.status(409).json({ error: 'email already exists' });

  const passwordHash = await hashPassword(password);
  const u = await pool.query(
    'insert into users(email,password_hash) values($1,$2) returning id,email',
    [email, passwordHash]
  );
  const user = u.rows[0];

  const ws = await getOrCreateWorkspace();
  await pool.query(
    'insert into workspace_members(workspace_id,user_id,role) values($1,$2,$3) on conflict do nothing',
    [ws.id, user.id, 'admin']
  );

  req.session.userId = user.id;
  req.session.email = user.email;
  req.session.workspaceId = ws.id;

  res.json({ user });
});

router.post('/login', async (req, res) => {
  const parsed = credSchema.safeParse(req.body);
  if (!parsed.success) return res.status(400).json({ error: 'invalid input' });

  const { email, password } = parsed.data;
  const r = await pool.query('select id,email,password_hash from users where email=$1', [email]);
  const user = r.rows[0];
  if (!user) return res.status(401).json({ error: 'invalid credentials' });

  const ok = await verifyPassword(password, user.password_hash);
  if (!ok) return res.status(401).json({ error: 'invalid credentials' });

  const ws = await getOrCreateWorkspace();
  await pool.query(
    'insert into workspace_members(workspace_id,user_id,role) values($1,$2,$3) on conflict do nothing',
    [ws.id, user.id, 'admin']
  );

  req.session.userId = user.id;
  req.session.email = user.email;
  req.session.workspaceId = ws.id;

  res.json({ user: { id: user.id, email: user.email } });
});

router.post('/logout', (req, res) => {
  req.session.destroy(() => res.json({ ok: true }));
});

export default router;
"""))

add("backend/src/routes/properties.js", textwrap.dedent("""\
import { Router } from 'express';
import { z } from 'zod';
import { requireAuth, requireWorkspace } from '../auth/middleware.js';
import { pool } from '../db/pool.js';

const router = Router();

router.get('/', requireAuth, requireWorkspace, async (req, res) => {
  const r = await pool.query(
    'select id,name,address from properties where workspace_id=$1 order by created_at desc',
    [req.session.workspaceId]
  );
  res.json(r.rows);
});

router.post('/', requireAuth, requireWorkspace, async (req, res) => {
  const schema = z.object({ name: z.string().min(1), address: z.string().optional() });
  const parsed = schema.safeParse(req.body);
  if (!parsed.success) return res.status(400).json({ error: 'invalid input' });

  const r = await pool.query(
    'insert into properties(workspace_id,name,address) values($1,$2,$3) returning id,name,address',
    [req.session.workspaceId, parsed.data.name, parsed.data.address || null]
  );
  res.json(r.rows[0]);
});

router.get('/:id', requireAuth, requireWorkspace, async (req, res) => {
  const p = await pool.query(
    'select id,name,address from properties where workspace_id=$1 and id=$2',
    [req.session.workspaceId, req.params.id]
  );
  if (!p.rows[0]) return res.status(404).json({ error: 'not found' });

  const u = await pool.query(
    'select unit_label from property_units where property_id=$1 order by unit_label asc',
    [req.params.id]
  );

  res.json({ ...p.rows[0], units: u.rows.map(x => x.unit_label) });
});

router.put('/:id/units', requireAuth, requireWorkspace, async (req, res) => {
  const schema = z.object({ units: z.array(z.string().min(1)).default([]) });
  const parsed = schema.safeParse(req.body);
  if (!parsed.success) return res.status(400).json({ error: 'invalid input' });

  await pool.query('delete from property_units where property_id=$1', [req.params.id]);
  for (const unit of parsed.data.units) {
    await pool.query(
      'insert into property_units(property_id,unit_label) values($1,$2) on conflict do nothing',
      [req.params.id, unit.trim()]
    );
  }

  res.json({ ok: true });
});

export default router;
"""))

add("backend/src/routes/reports.js", textwrap.dedent("""\
import { Router } from 'express';
import { requireAuth, requireWorkspace } from '../auth/middleware.js';
import { pool } from '../db/pool.js';

const router = Router();

router.get('/income', requireAuth, requireWorkspace, async (req, res) => {
  const { from, to } = req.query;
  const params = [req.session.workspaceId];
  let where = 'where workspace_id=$1';

  if (from) { params.push(from); where += ` and received_date >= $${params.length}`; }
  if (to)   { params.push(to);   where += ` and received_date <= $${params.length}`; }

  const total = await pool.query(`select coalesce(sum(amount),0) as total from rent_payments ${where}`, params);
  const byUnit = await pool.query(
    `select unit_label as unit, coalesce(sum(amount),0) as total from rent_payments ${where} group by unit_label order by total desc`,
    params
  );

  res.json({
    total: Number(total.rows[0].total),
    byProperty: [],
    byUnit: byUnit.rows.map(r => ({ unit: r.unit, total: Number(r.total) }))
  });
});

export default router;
"""))

# ---------------- FRONTEND ----------------
add("frontend/package.json", json.dumps({
  "name": "ppm-frontend",
  "version": "0.1.0",
  "private": True,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.26.2"
  },
  "devDependencies": {
    "@vitejs/plugin-react": "^4.3.1",
    "autoprefixer": "^10.4.20",
    "postcss": "^8.4.41",
    "tailwindcss": "^3.4.10",
    "vite": "^5.4.2"
  }
}, indent=2))

add("frontend/vite.config.js", "import { defineConfig } from 'vite'\nimport react from '@vitejs/plugin-react'\nexport default defineConfig({ plugins: [react()] })\n")
add("frontend/postcss.config.js", "export default { plugins: { tailwindcss: {}, autoprefixer: {} } }\n")
add("frontend/tailwind.config.js", "export default { content: ['./index.html','./src/**/*.{js,jsx}'], theme: { extend: {} }, plugins: [] }\n")
add("frontend/.env.example", "VITE_API_URL=http://localhost:8080\n")

add("frontend/index.html", textwrap.dedent("""\
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Portfolio Manager</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
"""))

add("frontend/src/index.css", "@tailwind base;\n@tailwind components;\n@tailwind utilities;\nhtml,body{height:100%}\n")

add("frontend/src/lib/api.js", textwrap.dedent("""\
const BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8080';

export async function api(path, options = {}) {
  const res = await fetch(`${BASE_URL}${path}`, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options
  });
  const text = await res.text();
  const data = text ? JSON.parse(text) : null;
  if (!res.ok) throw new Error(data?.error || `API error ${res.status}`);
  return data;
}
"""))

add("frontend/src/context/AuthContext.jsx", textwrap.dedent("""\
import { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../lib/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try { setUser((await api('/me')).user); }
      catch { setUser(null); }
      finally { setLoading(false); }
    })();
  }, []);

  async function login(email, password) {
    const res = await api('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) });
    setUser(res.user);
  }

  async function register(email, password) {
    const res = await api('/auth/register', { method: 'POST', body: JSON.stringify({ email, password }) });
    setUser(res.user);
  }

  async function logout() { await api('/auth/logout', { method: 'POST' }); setUser(null); }

  return <AuthContext.Provider value={{ user, loading, login, register, logout }}>{children}</AuthContext.Provider>;
}
export function useAuth() { return useContext(AuthContext); }
"""))

add("frontend/src/pages/Login.jsx", textwrap.dedent("""\
import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

export default function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [email,setEmail]=useState('');
  const [password,setPassword]=useState('');
  const [err,setErr]=useState('');

  async function submit(e){
    e.preventDefault();
    try { await login(email,password); nav('/app'); }
    catch(e){ setErr(e.message); }
  }

  return (
    <div className="min-h-screen bg-gray-100 flex items-center justify-center p-6">
      <div className="w-full max-w-md bg-white rounded-xl shadow-sm border p-6">
        <div className="text-xl font-bold">Portfolio Manager</div>
        <div className="text-sm text-gray-500 mt-1">Sign in</div>

        <form onSubmit={submit} className="mt-6 space-y-3">
          <input className="w-full border rounded-lg px-3 py-2" placeholder="Email" value={email} onChange={e=>setEmail(e.target.value)} />
          <input className="w-full border rounded-lg px-3 py-2" type="password" placeholder="Password" value={password} onChange={e=>setPassword(e.target.value)} />
          {err && <div className="text-sm text-red-600">{err}</div>}
          <button className="w-full bg-blue-600 hover:bg-blue-700 text-white rounded-lg py-2">Login</button>
        </form>

        <div className="text-sm text-gray-600 mt-4">
          New here? <Link className="text-blue-600 hover:underline" to="/register">Create an account</Link>
        </div>
      </div>
    </div>
  );
}
"""))

add("frontend/src/pages/Register.jsx", textwrap.dedent("""\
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
"""))

add("frontend/src/pages/Dashboard.jsx", textwrap.dedent("""\
export default function Dashboard(){
  return <div className="p-6">Dashboard placeholder (project generated). Next: add Property UI + QBO mapping screens.</div>;
}
"""))

add("frontend/src/App.jsx", textwrap.dedent("""\
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import Login from './pages/Login';
import Register from './pages/Register';
import Dashboard from './pages/Dashboard';
import './index.css';

function Protected({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="p-6">Loading…</div>;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<Login/>}/>
          <Route path="/register" element={<Register/>}/>
          <Route path="/app" element={<Protected><Dashboard/></Protected>}/>
          <Route path="/" element={<Navigate to="/app" replace/>}/>
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
"""))

add("frontend/src/main.jsx", textwrap.dedent("""\
import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.jsx'
ReactDOM.createRoot(document.getElementById('root')).render(
  <React.StrictMode><App/></React.StrictMode>
)
"""))

# Write files
def write_all():
    if ROOT.exists():
        import shutil
        shutil.rmtree(ROOT)
    for path, content in FILES.items():
        p = ROOT / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")
    print(f"✅ Created {ROOT} with {len(FILES)} files")

if __name__ == "__main__":
    write_all()