# API Request Tester

An interactive CLI tool for testing REST APIs with saved profiles, environment variables, request chaining, and formatted response output.

## Features

- **All HTTP Methods:** GET, POST, PUT, PATCH, DELETE support
- **Custom Headers:** Add authorization tokens, content types, and custom headers
- **Query Parameters:** Build query strings interactively
- **JSON Body Editor:** Compose request bodies with syntax highlighting
- **Response Formatting:** Syntax-highlighted JSON responses with status codes
- **Request Profiles:** Save and reload frequently used API calls
- **Environment Variables:** Configure base URLs, tokens, and shared variables
- **Request Chaining:** Use output from one request as input to another
- **cURL Export:** Export any request as a cURL command
- **Request History:** Browse past requests with timestamps

## Installation

```bash
cd api-tester
pip install -r requirements.txt
```

## Dependencies

- `requests` — HTTP client
- `questionary` — Interactive menus
- `rich` — Syntax highlighting and formatted output
- `pyyaml` — Configuration file support

## Usage

```bash
python3 api_tester.py
```

Follow the interactive menu to:
1. Choose an HTTP method
2. Enter the URL (or use a saved profile)
3. Add headers, query params, or a body
4. Send the request and view the formatted response
5. Save the request as a profile for reuse
