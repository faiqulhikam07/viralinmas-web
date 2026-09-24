module.exports = {
  apps: [
    {
      name: "viralinmas-api",
      cwd: "/root/viralinmas/viralinmas-web/backend",
      script: ".venv/bin/python",
      args: "-m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 2",
      max_memory_restart: "450M",
      autorestart: true,
      restart_delay: 3000,
      max_restarts: 10,
      env: {
        APP_ENV: "production",
        PYTHONUNBUFFERED: "1",
      },
    },
    {
      // Dedicated customer-auth transport. It shares the Web/API environment
      // contract, but is intentionally not part of the Payment Bot process.
      name: "viralinmas-login-bot",
      cwd: "/root/viralinmas/viralinmas-web/backend",
      script: ".venv/bin/python",
      args: "scripts/run_customer_login_bot.py",
      max_memory_restart: "200M",
      autorestart: true,
      restart_delay: 5000,
      max_restarts: 10,
      env: {
        APP_ENV: "production",
        PYTHONUNBUFFERED: "1",
      },
    },
    {
      // Legacy full-VPS frontend entry. The current public storefront is
      // deployed by Netlify and does not run this process in production.
      name: "viralinmas-web",
      cwd: "/root/viralinmas/viralinmas-web/frontend",
      script: "node_modules/next/dist/bin/next",
      args: "start -p 3000",
      max_memory_restart: "500M",
      autorestart: true,
      restart_delay: 3000,
      max_restarts: 10,
      env: {
        NODE_ENV: "production",
        PORT: 3000,
      },
    },
    {
      name: "payment-bot",
      cwd: "/root/viralinmas/payment-bot",
      script: ".venv/bin/python",
      args: "main.py",
      max_memory_restart: "400M",
      autorestart: true,
      restart_delay: 5000,
      max_restarts: 10,
      env: {
        APP_ENV: "production",
        PYTHONUNBUFFERED: "1",
      },
    },
  ],
};
