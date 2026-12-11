import os

import uvicorn

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"\n  Federal Proposal Scanner → http://localhost:{port}\n")
    uvicorn.run("fps.app:app", host="127.0.0.1", port=port, reload=False)
