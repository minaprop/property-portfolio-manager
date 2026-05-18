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
