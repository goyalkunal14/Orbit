# Orbit on Render

Upload this directory's contents to the root of a private GitHub repository. Confirm cloud.py, index.html and render.yaml are at the top level. Never upload passwords, databases or .env files.

In Render select New → Blueprint and connect the repository. Supply DEMO_PASSWORD when prompted. Use a unique random password with at least 16 ASCII characters. Review the free plan and deploy. Alternatively choose New → Web Service, Python 3 and use the build and start commands in render.yaml. Set the health check to /health and add DEMO_PASSWORD under Environment. Only deploy one instance with one synchronous worker.

Visit the HTTPS URL. Username is orbit. Use the password you configured. Open Live feed and try posting a food offer. Check Inbox for replies. The health endpoint returns {"ok":true} without authentication.

All authenticated users control the same simulated agents. Keep access private and use fictional data. The in-memory demo resets whenever the worker restarts or sleeps. Refresh stale pages. The hosted version uses templates and a fictional hardware profile. For real Linux hardware and local Ollama see README.md and run dashboard.py locally. The local dashboard does not use the cloud password.
