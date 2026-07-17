# DataOS 最终验证命令

生成时间：`2026-07-15T21:09:29.289426+00:00`

所有耗时和退出码均来自本次脚本实际运行；输出仅保留末尾 4,000 个字符。

## ruff_format

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`0.252s`
- 命令：`<repo>\.venv\Scripts\python.exe -m ruff format --check backend scripts`

```text
91 files already formatted
```

## ruff_lint

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`0.246s`
- 命令：`<repo>\.venv\Scripts\python.exe -m ruff check backend scripts`

```text
All checks passed!
```

## mypy

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`1.411s`
- 命令：`<repo>\.venv\Scripts\python.exe -m mypy --config-file backend/pyproject.toml backend/app scripts`

```text
Success: no issues found in 74 source files
```

## frontend_lint

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`7.070s`
- 命令：`"C:\Program Files\nodejs\npm.cmd" --prefix frontend run lint`

```text
> dataos-frontend@0.1.0 lint
> eslint . --max-warnings=0
```

## frontend_typecheck

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`2.357s`
- 命令：`"C:\Program Files\nodejs\npm.cmd" --prefix frontend run typecheck`

```text
> dataos-frontend@0.1.0 typecheck
> tsc -b --pretty false
```

## backend_tests

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`22.719s`
- 命令：`<repo>\.venv\Scripts\python.exe -m pytest backend/tests -q`

```text
........................................................................ [ 51%]
.....................................................................    [100%]
============================== warnings summary ===============================
.venv\Lib\site-packages\fastapi\testclient.py:1
  <repo>\.venv\Lib\site-packages\fastapi\testclient.py:1: StarletteDeprecationWarning: Using `httpx` with `starlette.testclient` is deprecated; install `httpx2` instead.
    from starlette.testclient import TestClient as TestClient  # noqa

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
141 passed, 1 warning in 21.27s
```

## frontend_tests

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`10.407s`
- 命令：`"C:\Program Files\nodejs\npm.cmd" --prefix frontend test -- --run`

```text
> dataos-frontend@0.1.0 test
> vitest --run


 RUN  v4.1.10 <repo>/frontend


 Test Files  4 passed (4)
      Tests  6 passed (6)
   Start at  05:09:03
   Duration  8.69s (transform 316ms, setup 3.08s, import 3.16s, tests 1.03s, environment 23.78s)
```

## frontend_build

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`2.945s`
- 命令：`"C:\Program Files\nodejs\npm.cmd" --prefix frontend run build`

```text
> dataos-frontend@0.1.0 build
> tsc -b && vite build

[36mvite v8.1.4 [32mbuilding client environment for production...[36m[39m
[2K
transforming...✓ 25 modules transformed.
rendering chunks...
computing gzip size...
dist/index.html                   0.59 kB │ gzip:  0.40 kB
dist/assets/index-ChL370kN.css   21.31 kB │ gzip:  5.65 kB
dist/assets/index-B1YEKjTs.js   216.54 kB │ gzip: 68.07 kB

[32m✓ built in 140ms[39m
```

## seed_fresh_database

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`2.834s`
- 命令：`<repo>\.venv\Scripts\python.exe scripts/seed.py --reset`

```text
{
  "database_path": "C:\\Users\\Lenovo\\Documents\\企业系统\\data\\dataos.db",
  "seeded_suppliers": 10,
  "ingested_documents": 16,
  "ingested_chunks": 47,
  "ingested_types": [
    "csv",
    "docx",
    "md",
    "pdf",
    "txt",
    "xlsx"
  ],
  "ingestion_status": "COMPLETED"
}
```

## evaluation_baseline

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`2.942s`
- 命令：`<repo>\.venv\Scripts\python.exe scripts/run_eval.py --strategy bm25 --output artifacts/eval/baseline.json`

```text
strategy=bm25 cases=10 recall_at_k=0.7500 false_recall_rate=0.0000
```

## evaluation_optimized

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`2.813s`
- 命令：`<repo>\.venv\Scripts\python.exe scripts/run_eval.py --strategy hybrid --output artifacts/eval/optimized.json --compare artifacts/eval/baseline.json --report artifacts/eval/comparison.md`

```text
strategy=hybrid cases=10 recall_at_k=0.8333 false_recall_rate=0.0000
adopted=True report=<repo>\artifacts\eval\comparison.md
```

## smoke_four_query_modes

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`3.684s`
- 命令：`<repo>\.venv\Scripts\python.exe scripts/smoke_demo.py --database artifacts/runtime/verification.db --upload-dir artifacts/runtime/verification-uploads --reset`

```text
{
  "database_path": "C:\\Users\\Lenovo\\Documents\\企业系统\\artifacts\\runtime\\verification.db",
  "seeded_suppliers": 10,
  "ingested_documents": 16,
  "ingested_chunks": 47,
  "ingested_types": [
    "csv",
    "docx",
    "md",
    "pdf",
    "txt",
    "xlsx"
  ],
  "query_modes": [
    "HYBRID",
    "NO_ANSWER",
    "STRUCTURED",
    "UNSTRUCTURED"
  ],
  "query_results": [
    {
      "question": "哪个部门的合同总金额最高？",
      "mode": "STRUCTURED",
      "answer": "技术创新部的合同金额为74000000。",
      "confidence": 0.95,
      "citation_count": 0,
      "trace_id": "a07283d996bb4d90bbeacf3383d15892"
    },
    {
      "question": "星海数科第二版测试报告中的主要技术短板是什么？",
      "mode": "UNSTRUCTURED",
      "answer": "旧版数据库驱动兼容性不足，必须通过代理适配层接入，批量采集吞吐下降约 12%。",
      "confidence": 0.8275000000000001,
      "citation_count": 1,
      "trace_id": "111d476f9d644a179c2dc82eb6911677"
    },
    {
      "question": "合同金额最高的供应商在测试报告中有哪些交付风险？",
      "mode": "HYBRID",
      "answer": "结构化结果：云岚智算有限公司的合同金额为32000000。 文档证据：专有网络迁移工具在完全离线区域无法执行增量同步，交付依赖定制网关。",
      "confidence": 0.88875,
      "citation_count": 1,
      "trace_id": "57e854cf0a8e46098bcbf0404f0080fd"
    },
    {
      "question": "火星量子传送门专利编号是什么？",
      "mode": "NO_ANSWER",
      "answer": "现有数据和文档中没有足够证据回答该问题。",
      "confidence": 0.0,
      "citation_count": 0,
      "trace_id": "ee8fd4ead15c4db882c66d8c8054d68f"
    }
  ]
}
```

## docker_compose_config

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`0.458s`
- 命令：`"C:\Program Files\Docker\Docker\resources\bin\docker.EXE" compose config`

```text
name: dataos
services:
  backend:
    build:
      context: <repo>
      dockerfile: backend/Dockerfile
    environment:
      DATAOS_ARTIFACT_DIR: /app/artifacts
      DATAOS_DATA_DIR: /app/runtime
      DATAOS_DATABASE_URL: sqlite+pysqlite:////app/runtime/dataos.db
      DATAOS_MODE: LOCAL
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=2)
      timeout: 3s
      interval: 10s
      retries: 10
      start_period: 15s
    networks:
      default: null
    ports:
      - mode: ingress
        target: 8000
        published: "8000"
        protocol: tcp
    restart: unless-stopped
    volumes:
      - type: volume
        source: dataos-runtime
        target: /app/runtime
        volume: {}
      - type: volume
        source: dataos-artifacts
        target: /app/artifacts
        volume: {}
  frontend:
    build:
      context: <repo>
      dockerfile: frontend/Dockerfile
    depends_on:
      backend:
        condition: service_healthy
        required: true
    networks:
      default: null
    ports:
      - mode: ingress
        target: 80
        published: "8080"
        protocol: tcp
    restart: unless-stopped
networks:
  default:
    name: dataos_default
volumes:
  dataos-artifacts:
    name: dataos_dataos-artifacts
  dataos-runtime:
    name: dataos_dataos-runtime
```

## docker_daemon_probe

- 必需门禁：`false`
- 退出码：`1`
- 耗时：`0.580s`
- 命令：`"C:\Program Files\Docker\Docker\resources\bin\docker.EXE" info --format {{.ServerVersion}}`

```text
failed to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine; check if the path is correct and if the daemon is running: open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified.
```

## repository_safety_audit

- 必需门禁：`true`
- 退出码：`0`
- 耗时：`0.295s`
- 命令：`internal "tracked-file safety and completeness audit"`

```text
{
  "tracked_files_scanned": 168,
  "issues": []
}
```
