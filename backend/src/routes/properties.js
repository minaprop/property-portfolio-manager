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
