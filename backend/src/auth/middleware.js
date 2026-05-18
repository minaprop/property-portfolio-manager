export function requireAuth(req, res, next) {
  if (!req.session?.userId) return res.status(401).json({ error: 'unauthorized' });
  next();
}
export function requireWorkspace(req, res, next) {
  if (!req.session?.workspaceId) return res.status(400).json({ error: 'workspace not set' });
  next();
}
