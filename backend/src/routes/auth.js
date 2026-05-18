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
