const { spawn, execFileSync } = require("node:child_process");
const net = require("node:net");
const path = require("node:path");
const { existsSync } = require("node:fs");

const root = path.resolve(__dirname, "..");
const appRoot = path.join(root, "quotation_format-main", "quotation_format-main");
const pingoRoot = path.join(root, "Pingo-Quotation-generator-main", "Pingo-Quotation-generator-main");
const backendRoot = path.join(appRoot, "backend");
const frontendRoot = path.join(appRoot, "frontend");
const python = process.platform === "win32"
  ? path.join(backendRoot, "venv", "Scripts", "python.exe")
  : path.join(backendRoot, "venv", "bin", "python");
const vite = path.join(frontendRoot, "node_modules", "vite", "bin", "vite.js");
const pingoVite = path.join(pingoRoot, "node_modules", "vite", "bin", "vite.js");

const services = [
  {
    name: "backend",
    host: "127.0.0.1",
    port: 8000,
    url: "http://127.0.0.1:8000/health",
    command: python,
    args: ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
    cwd: backendRoot,
    isReady: async (response) => {
      if (!response.ok) return false;
      const body = await response.json();
      return body.status === "ok";
    },
  },
  {
    name: "frontend",
    host: "127.0.0.1",
    port: 5174,
    url: "http://127.0.0.1:5174/",
    command: process.execPath,
    args: [vite, "--host", "127.0.0.1", "--port", "5174", "--strictPort"],
    cwd: frontendRoot,
    isReady: async (response) => {
      if (!response.ok) return false;
      const html = await response.text();
      return html.includes("<title>AlphaNumeric | Project Management</title>");
    },
  },
  {
    name: "pingo-screens",
    host: "127.0.0.1",
    port: 8081,
    url: "http://127.0.0.1:8081/",
    command: process.execPath,
    args: [pingoVite, "--host", "127.0.0.1", "--port", "8080", "--strictPort"],
    cwd: pingoRoot,
    isReady: async (response) => {
      if (!response.ok) return false;
      const html = await response.text();
      return html.includes("<title>Alpha Quote Studio</title>");
    },
  },
];

const children = [];
let stopping = false;
let stopPromise;
const keepAlive = setInterval(() => {}, 60_000);

function log(service, message) {
  process.stdout.write(`[${service}] ${message}\n`);
}

function canBind(host, port) {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once("error", (error) => {
      if (error.code === "EADDRINUSE") {
        resolve(false);
      } else {
        reject(error);
      }
    });
    server.listen(port, host, () => {
      server.close((error) => {
        if (error) reject(error);
        else resolve(true);
      });
    });
  });
}

function listenerPid(port) {
  if (process.platform !== "win32") return null;
  try {
    const output = execFileSync("netstat", ["-ano", "-p", "tcp"], {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
    });
    for (const line of output.split(/\r?\n/)) {
      const columns = line.trim().split(/\s+/);
      if (columns[1]?.endsWith(`:${port}`) && columns[3] === "LISTENING") {
        return columns[4];
      }
    }
  } catch {
    return null;
  }
  return null;
}

async function isHealthy(service) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 1500);
  try {
    const response = await fetch(service.url, { signal: controller.signal });
    return await service.isReady(response);
  } catch {
    return false;
  } finally {
    clearTimeout(timer);
  }
}

function formatPortConflict(service) {
  const pid = listenerPid(service.port);
  const owner = pid ? ` (listening PID ${pid})` : "";
  return `Port ${service.port} is occupied by a service that is not the expected AlphaNumeric ${service.name}${owner}.`;
}

function stopChild(child) {
  if (child.exitCode !== null || child.signalCode !== null) {
    return Promise.resolve();
  }
  return new Promise((resolve) => {
    const timeout = setTimeout(() => {
      if (child.exitCode === null && child.signalCode === null) {
        child.kill("SIGKILL");
      }
      resolve();
    }, 5000);
    child.once("exit", () => {
      clearTimeout(timeout);
      resolve();
    });
    child.kill();
  });
}

function stopAll(exitCode = 0) {
  if (stopPromise) return stopPromise;
  stopping = true;
  clearInterval(keepAlive);
  log("startup", "Stopping managed services...");
  stopPromise = Promise.all(children.map(({ child }) => stopChild(child)))
    .then(() => {
      process.exitCode = exitCode;
    });
  return stopPromise;
}

function start(service) {
  log(service.name, `Starting on http://127.0.0.1:${service.port}`);
  const child = spawn(service.command, service.args, {
    cwd: service.cwd,
    env: process.env,
    stdio: ["ignore", "pipe", "pipe"],
    windowsHide: true,
  });
  const entry = { child, ready: false };
  children.push(entry);

  for (const stream of [child.stdout, child.stderr]) {
    let pending = "";
    stream.setEncoding("utf8");
    stream.on("data", (chunk) => {
      pending += chunk;
      const lines = pending.split(/\r?\n/);
      pending = lines.pop();
      for (const line of lines) {
        if (line) log(service.name, line);
      }
    });
    stream.on("end", () => {
      if (pending) log(service.name, pending);
    });
  }

  child.once("error", (error) => {
    log(service.name, `Failed to start: ${error.message}`);
    if (!stopping) void stopAll(1);
  });
  child.once("exit", (code, signal) => {
    if (stopping) return;
    const status = signal ? `signal ${signal}` : `exit code ${code}`;
    log(service.name, `Stopped unexpectedly (${status}).`);
    void stopAll(1);
  });
  return entry;
}

async function waitUntilReady(service, entry) {
  const deadline = Date.now() + 60_000;
  while (Date.now() < deadline) {
    if (entry.child.exitCode !== null || entry.child.signalCode !== null) {
      throw new Error(`${service.name} exited before becoming ready.`);
    }
    if (await isHealthy(service)) {
      entry.ready = true;
      log(service.name, "Ready.");
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 500));
  }
  throw new Error(`${service.name} did not become ready within 60 seconds.`);
}

async function run() {
  if (!existsSync(python)) {
    throw new Error(`Backend virtual-environment Python not found: ${python}`);
  }
  if (!existsSync(vite)) {
    throw new Error(`Main frontend Vite installation not found: ${vite}`);
  }
  if (!existsSync(pingoVite)) {
    throw new Error(`Original Pingo Screens Vite installation not found: ${pingoVite}`);
  }
  const toStart = [];
  for (const service of services) {
    if (await canBind(service.host, service.port)) {
      toStart.push(service);
    } else if (await isHealthy(service)) {
      log(service.name, `Already running and healthy on port ${service.port}; reusing it.`);
    } else {
      throw new Error(formatPortConflict(service));
    }
  }

  process.on("SIGINT", () => {
    void stopAll(130);
  });
  process.on("SIGTERM", () => {
    void stopAll(143);
  });

  const started = toStart.map((service) => [service, start(service)]);
  for (const [service, entry] of started) {
    await waitUntilReady(service, entry);
  }

  log("startup", "All integrated services are ready.");
  log("startup", "Open http://127.0.0.1:5174");
  log("startup", "Pingo Screens is available at http://localhost:8081");
}

run().catch(async (error) => {
  log("startup", error instanceof Error ? error.message : String(error));
  await stopAll(1);
});
