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

const allowedOrigins = [
  process.env.APP_ORIGIN || "http://localhost:5173"
];

app.use(cors({
  origin: (origin, cb) => {
    // allow non-browser clients (curl/postman) where Origin may be undefined
    if (!origin) return cb(null, true);

    if (allowedOrigins.includes(origin)) return cb(null, true);

    // return a clear error instead of silent failure
    return cb(new Error(`CORS blocked origin: ${origin}`));
  },
  credentials: true,
  methods: ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
  allowedHeaders: ["Content-Type"]
}));

// explicitly handle preflight for all routes
app.options("*", cors());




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
