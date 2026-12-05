import { spawn, type ChildProcess } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import express, { type Request, type Response } from 'express';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const PORT = Number(process.env.PORT) || 3000;
const FASTAPI_HOST = '127.0.0.1';
const FASTAPI_PORT = Number(process.env.SEEK_API_PORT) || 8000;
const FASTAPI_BASE_URL = `http://${FASTAPI_HOST}:${FASTAPI_PORT}`;
const BACKEND_DIR = path.resolve(__dirname, 'backend');
const PYDEPS_DIR = path.join(BACKEND_DIR, '.pydeps');
const MAX_SOURCE_LENGTH = 200_000;

let fastapiProcess: ChildProcess | null = null;
let fastapiReady = false;

function buildPythonEnv(): NodeJS.ProcessEnv {
  const existing = process.env.PYTHONPATH;
  const parts: string[] = [];
  if (fs.existsSync(PYDEPS_DIR)) {
    parts.push(PYDEPS_DIR);
  }
  parts.push(BACKEND_DIR);
  if (existing) {
    parts.push(existing);
  }
  return {
    ...process.env,
    PYTHONUNBUFFERED: '1',
    PYTHONPATH: parts.join(path.delimiter),
  };
}

async function checkFastApiHealth(): Promise<boolean> {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 1000);
    const res = await fetch(`${FASTAPI_BASE_URL}/api/health`, {
      signal: controller.signal,
    });
    clearTimeout(timer);
    return res.ok;
  } catch {
    return false;
  }
}

async function startFastApiBackend(): Promise<void> {
  if (await checkFastApiHealth()) {
    fastapiReady = true;
    console.log(`[SEEK] Connected to existing FastAPI backend at ${FASTAPI_BASE_URL}`);
    return;
  }

  fastapiProcess = spawn(
    'python3',
    [
      '-m',
      'uvicorn',
      'main:app',
      '--host',
      FASTAPI_HOST,
      '--port',
      String(FASTAPI_PORT),
    ],
    {
      cwd: BACKEND_DIR,
      shell: false,
      stdio: ['ignore', 'pipe', 'pipe'],
      env: buildPythonEnv(),
    }
  );

  fastapiProcess.stdout?.on('data', (chunk: Buffer) => {
    const line = chunk.toString().trim();
    if (line) console.log(`[FastAPI] ${line}`);
  });

  fastapiProcess.stderr?.on('data', (chunk: Buffer) => {
    const line = chunk.toString().trim();
    if (line) console.log(`[FastAPI] ${line}`);
  });

  fastapiProcess.on('exit', (code) => {
    fastapiReady = false;
    fastapiProcess = null;
    if (code !== null && code !== 0) {
      console.warn(`[SEEK] FastAPI process exited with code ${code}`);
    }
  });

  for (let attempt = 0; attempt < 25; attempt += 1) {
    if (await checkFastApiHealth()) {
      fastapiReady = true;
      console.log(`[SEEK] FastAPI backend ready at ${FASTAPI_BASE_URL}`);
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }

  console.warn('[SEEK] FastAPI backend did not respond in time; falling back to Python CLI bridge.');
}

function runPythonCli(args: string[], stdinPayload?: string): Promise<string> {
  return new Promise((resolve, reject) => {
    const proc = spawn('python3', ['cli.py', ...args], {
      cwd: BACKEND_DIR,
      shell: false,
      stdio: ['pipe', 'pipe', 'pipe'],
      env: buildPythonEnv(),
    });

    let stdout = '';
    let stderr = '';

    proc.stdout.on('data', (chunk: Buffer) => {
      stdout += chunk.toString();
    });

    proc.stderr.on('data', (chunk: Buffer) => {
      stderr += chunk.toString();
    });

    proc.on('error', (err) => reject(err));
    proc.on('close', (code) => {
      if (code === 0) {
        resolve(stdout);
      } else {
        reject(new Error(stderr || `Python CLI exited with code ${code}`));
      }
    });

    if (stdinPayload !== undefined) {
      proc.stdin.write(stdinPayload);
    }
    proc.stdin.end();
  });
}

function shutdownFastApi(): void {
  if (fastapiProcess && !fastapiProcess.killed) {
    fastapiProcess.kill('SIGTERM');
    fastapiProcess = null;
  }
}

process.on('SIGINT', () => {
  shutdownFastApi();
  process.exit(0);
});

process.on('SIGTERM', () => {
  shutdownFastApi();
  process.exit(0);
});

process.on('exit', () => {
  shutdownFastApi();
});

async function startServer(): Promise<void> {
  const app = express();
  app.use(express.json({ limit: '256kb' }));

  app.get('/api/health', async (_req: Request, res: Response) => {
    if (fastapiReady || (await checkFastApiHealth())) {
      fastapiReady = true;
      try {
        const upstream = await fetch(`${FASTAPI_BASE_URL}/api/health`);
        const data = await upstream.json();
        res.status(upstream.status).json({ ...data, transport: 'fastapi' });
        return;
      } catch {
        fastapiReady = false;
      }
    }
    res.json({
      status: 'ok',
      language: 'SEEK',
      stage: 2,
      capabilities: [
        'lexer',
        'parser',
        'semantic_analyzer',
        'planner',
        'source_executor',
        'runtime',
      ],
      transport: 'python-cli',
    });
  });

  app.get('/api/examples', async (_req: Request, res: Response) => {
    if (fastapiReady || (await checkFastApiHealth())) {
      fastapiReady = true;
      try {
        const upstream = await fetch(`${FASTAPI_BASE_URL}/api/examples`);
        const data = await upstream.json();
        res.status(upstream.status).json(data);
        return;
      } catch {
        fastapiReady = false;
      }
    }

    try {
      const output = await runPythonCli(['--examples']);
      res.json(JSON.parse(output));
    } catch (err) {
      res.status(500).json({
        error: 'Failed to load SEEK examples from backend.',
        detail: err instanceof Error ? err.message : String(err),
      });
    }
  });

  app.get('/api/fixtures', async (_req: Request, res: Response) => {
    if (fastapiReady || (await checkFastApiHealth())) {
      fastapiReady = true;
      try {
        const upstream = await fetch(`${FASTAPI_BASE_URL}/api/fixtures`);
        const data = await upstream.json();
        res.status(upstream.status).json(data);
        return;
      } catch {
        fastapiReady = false;
      }
    }

    try {
      const output = await runPythonCli(['--fixtures']);
      res.json(JSON.parse(output));
    } catch (err) {
      res.status(500).json({
        error: 'Failed to load SEEK simulated fixtures from backend.',
        detail: err instanceof Error ? err.message : String(err),
      });
    }
  });

  const handleValidate = async (req: Request, res: Response) => {
    const source = req.body?.source;
    if (typeof source !== 'string') {
      res.status(400).json({ error: "Request body must include a string 'source' field." });
      return;
    }
    if (source.length > MAX_SOURCE_LENGTH) {
      res.status(413).json({
        error: `SEEK source exceeds maximum allowed length of ${MAX_SOURCE_LENGTH} characters.`,
      });
      return;
    }

    if (fastapiReady || (await checkFastApiHealth())) {
      fastapiReady = true;
      try {
        const upstream = await fetch(`${FASTAPI_BASE_URL}/api/validate`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ source }),
        });
        const data = await upstream.json();
        res.status(upstream.status).json(data);
        return;
      } catch {
        fastapiReady = false;
      }
    }

    try {
      const output = await runPythonCli(['--validate'], JSON.stringify({ source }));
      res.json(JSON.parse(output));
    } catch (err) {
      res.status(500).json({
        error: 'Failed to execute SEEK static analyzer.',
        detail: err instanceof Error ? err.message : String(err),
      });
    }
  };

  const handleRun = async (req: Request, res: Response) => {
    const source = req.body?.source;
    const fixtures = req.body?.fixtures;
    if (typeof source !== 'string') {
      res.status(400).json({ error: "Request body must include a string 'source' field." });
      return;
    }
    if (source.length > MAX_SOURCE_LENGTH) {
      res.status(413).json({
        error: `SEEK source exceeds maximum allowed length of ${MAX_SOURCE_LENGTH} characters.`,
      });
      return;
    }
    if (fixtures !== undefined && (typeof fixtures !== 'object' || fixtures === null || Array.isArray(fixtures))) {
      res.status(400).json({ error: "Optional 'fixtures' field must be an object keyed by source name." });
      return;
    }

    const bodyPayload = fixtures ? { source, fixtures } : { source };

    if (fastapiReady || (await checkFastApiHealth())) {
      fastapiReady = true;
      try {
        const upstream = await fetch(`${FASTAPI_BASE_URL}/api/run`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(bodyPayload),
        });
        const data = await upstream.json();
        res.status(upstream.status).json(data);
        return;
      } catch {
        fastapiReady = false;
      }
    }

    try {
      const output = await runPythonCli(['--run'], JSON.stringify(bodyPayload));
      res.json(JSON.parse(output));
    } catch (err) {
      res.status(500).json({
        error: 'Failed to execute SEEK runtime.',
        detail: err instanceof Error ? err.message : String(err),
      });
    }
  };

  app.post('/api/validate', handleValidate);
  app.post('/api/analyze', handleValidate);
  app.post('/api/run', handleRun);
  app.post('/api/execute', handleRun);

  if (process.env.NODE_ENV !== 'production') {
    const { createServer: createViteServer } = await import('vite');
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distDir = path.resolve(__dirname, 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req: Request, res: Response) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`[SEEK Studio] Listening on http://0.0.0.0:${PORT}`);
    // Launch FastAPI asynchronously so port 3000 binds immediately without blocking readiness probes.
    void startFastApiBackend();
  });
}

startServer().catch((err) => {
  console.error('[SEEK Studio] Fatal server startup error:', err);
  process.exit(1);
});
