# DuckyLab

**DuckyLab** is a USB Rubber Ducky emulator and payload simulation platform. It allows you to write, test, and debug DuckyScript payloads without requiring physical hardware.

## Overview

DuckyLab provides a web-based IDE and API for working with DuckyScript payloads, the scripting language used by Hak5 USB Rubber Ducky devices. The platform includes:

- **Web IDE** for writing and editing payloads
- **REST API** for payload execution and management
- **WebSocket support** for real-time execution events
- **Multiple virtual machine providers** (simulator, QEMU/KVM, macOS)
- **Full DuckyScript language support** with commands, variables, control flow, and more
- **Keyboard layout support** for multiple distributions

## Features

| Feature | Status |
|---------|--------|
| DuckyScript parsing and validation | ✅ Implemented |
| Text injection (STRING, STRINGLN) | ✅ Implemented |
| Delays and timing (DELAY, JITTER) | ✅ Implemented |
| Keyboard keys (ENTER, SPACE, TAB, ESC, etc.) | ✅ Implemented |
| Modifier keys (CTRL, SHIFT, ALT, GUI) | ✅ Implemented |
| Lock key simulation (CAPSLOCK, NUMLOCK, SCROLLOCK) | ✅ Simulated |
| Control flow (IF/ELSE/END_IF, WHILE/END_WHILE) | ✅ Implemented |
| Variables and operators | ✅ Implemented |
| Functions (FUNCTION/END_FUNCTION, RETURN) | ✅ Implemented |
| Device-specific commands (ATTACKMODE, LED_*) | ⚠️ Device-only |
| Random functions (RANDOM_*) | ✅ Implemented |
| OS detection ($_OS) | ✅ Simulated |
| Web-based IDE interface | ✅ Implemented |
| REST API for project management | ✅ Implemented |
| Real-time execution events via WebSocket | ✅ Implemented |
| Multiple OS target support (Windows, macOS, Linux) | ✅ Implemented |
| Keyboard layout support (en-us, es-es, es-419) | ✅ Implemented |

## Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/Max-arango/DuckyLab.git
cd DuckyLab

# Install dependencies
pip install -r requirements.txt

# Run the application
uvicorn main:app --reload
```

The application will be available at `http://localhost:8000`.

### Using the API

#### Health Check
```bash
curl http://localhost:8000/api/health
```

#### List Available Providers
```bash
curl http://localhost:8000/api/providers
```

#### List Keyboard Layouts
```bash
curl http://localhost:8000/api/layouts
```

#### Validate a Payload
```bash
curl -X POST http://localhost:8000/api/validate \
  -H "Content-Type: application/json" \
  -d {"code": "STRING Hola Mundo"}
```

#### Create a Project
```bash
curl -X POST http://localhost:8000/api/projects \
  -H "Content-Type: application/json" \
  -d {
    "name": "mi_payload",
    "code": "STRING Hola Mundo",
    "target_os": "WINDOWS",
    "layout": "en-us"
  }
```

#### Start Execution
```bash
curl -X POST http://localhost:8000/api/executions \
  -H "Content-Type: application/json" \
  -d {
    "code": "STRING Hola Mundo",
    "layout": "en-us",
    "provider": "simulator",
    "target_os": "WINDOWS"
  }
```

## Project Structure

```
DuckyLab/
├── LICENSE MIT
├── README.md
├── requirements.txt
├── main.py              # FastAPI application entry point
├── __init__.py          # Package initialization
├── ast_nodes.py         # AST node definitions for DuckyScript
├── command_registry.py  # Complete command registry (source of truth)
├── debugger.py          # Debugger functionality
├── errors.py            # Error definitions
├── interpreter.py       # Payload interpreter
├── keyboard.py          # Keyboard layout mappings
├── lexer.py             # Lexer for DuckyScript
├── parser.py            # Parser for DuckyScript
├── qemu.py              # QEMU/KVM virtualization provider
├── runner.py            # Execution manager
├── simulator.py         # Default simulator provider
├── store.py             # Persistent storage for projects and executions
├── validator.py         # Payload validation logic
├── macos_apple.py       # macOS Apple virtualization provider
├── command_registry.py# Command status registry
├── 01-informe-infraestructura-P0.md
├── 02-arquitectura.md
├── 03-seguridad.md
├── 04-duckyscript-soporte.md
├── 05-documentacion-educativa.md
├── 06-QA-pruebas.md
└── 07-roadmap.md
```

## API Documentation

The API is documented using OpenAPI/Swagger. Visit `http://localhost:8000/docs` to interact with the API documentation endpoint.

Endpoints include:
- `GET /api/health` - Health check with engine version
- `GET /api/audit` - Infrastructure audit
- `GET /api/providers` - List available virtualization providers
- `GET /api/vms` - List virtual machines
- `POST /api/vms/{provider}/{machine}/{action}` - VM control actions
- `GET /api/layouts` - List supported keyboard layouts
- `GET /api/commands` - List all DuckyScript commands
- `POST /api/validate` - Validate DuckyScript code
- Project CRUD operations (`/api/projects`)
- Execution management (`/api/executions`)
- WebSocket endpoint: `ws://localhost:8000/ws/executions/{eid}` for real-time events

## Documentation

Additional documentation is available in the Markdown files:

- `01-informe-infraestructura-P0.md` - Infrastructure report
- `02-arquitectura.md` - Architecture documentation
- `03-seguridad.md` - Security considerations
- `04-duckyscript-soporte.md` - DuckyScript support reference
- `05-documentacion-educativa.md` - Educational documentation
- `06-QA-pruebas.md` - QA and testing information
- `07-roadmap.md` - Project roadmap

## License

This project is licensed under the **MIT License** - see the [LICENSE](LICENSE) file for details.

Copyright (c) 2026 Max-Arango

## Acknowledgments

- DuckyScript specification by Hak5
- xkeyboard-config for keyboard distribution tables
- FastAPI, uvicorn, and the Python ecosystem