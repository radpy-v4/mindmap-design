# Open WebUI

605 files · 7572 symbols · 36 modules

## Open Webui Main
8 files · 6 symbols · open-webui-main/
[Related: Scripts]
- vite.config.ts
  open-webui-main/vite.config.ts · 102 lines
- contribution_stats.py
  open-webui-main/contribution_stats.py · 73 lines
  - is_text_file()
    > function · line 8
  - should_skip_file()
    > function · line 20
  - get_tracked_files()
    > function · line 31
  - main()
    > function · line 42
- svelte.config.js
  open-webui-main/svelte.config.js · 54 lines
- tailwind.config.js
  open-webui-main/tailwind.config.js · 44 lines
- i18next-parser.config.ts
  open-webui-main/i18next-parser.config.ts · 34 lines
- .eslintrc.cjs
  open-webui-main/.eslintrc.cjs · 32 lines
- hatch_build.py
  open-webui-main/hatch_build.py · 25 lines
  - CustomBuildHook
    > class · line 10
    - initialize()
- postcss.config.js
  open-webui-main/postcss.config.js · 6 lines

## Open Webui Main / Backend
1 file · 1 symbols · open-webui-main/backend/
- lock-licenses.py
  open-webui-main/backend/lock-licenses.py · 56 lines
  > Writes requirements-licenses.json: each package pinned in requirements.lock with its license from PyPI.
  - notice()
    > function · line 29

## Open Webui Main / Backend
5 files · 67 symbols · open-webui-main/backend/
[Related: Models]
[Related: Open Webui Main / Backend / Open Webui]
[Related: Open Webui / Utils]
- open_webui/internal/db.py #focal
  open-webui-main/backend/open_webui/internal/db.py · 596 lines
  - extract_ssl_params_from_url()
    > Strip SSL query-string parameters from a PostgreSQL URL.
  - JSONField
    > Store arbitrary Python objects as JSON-encoded TEXT.
    - process_bind_param()
    - process_result_value()
    - copy()
  - RDSIAMTokenAuth
    > class · line 212
    - client()
    - get_password()
  - reattach_ssl_params_to_url()
    > Re-append SSL query-string parameters to a cleaned PostgreSQL URL.
  - strip_unstorable_json()
    > Drop U+0000 and lone surrogates from every string, keys included.
  - dumps_json_for_db()
    > Serialize JSON for storage.
  - strip_nul_from_json()
    > Rewrite PostgreSQL json values still holding ``\u0000`` from before ``dumps_json_for_db`` stripped it.
  - enable_iam_token_auth()
    > function · line 260
  - create_sqlcipher_connection()
    > function · line 343
  - on_connect()
    > function · line 447
  - get_session()
    > Sync session generator — used ONLY for startup/config operations.
  - get_async_session()
    > Async session generator for FastAPI Depends().
  - … (+12 more)
- open_webui/storage/provider.py
  open-webui-main/backend/open_webui/storage/provider.py · 366 lines
  - StorageProvider
    > class · line 45
    - get_file()
    - upload_file()
    - delete_all_files()
    - delete_file()
  - LocalStorageProvider
    > class · line 63
    - upload_file()
    - get_file()
      > Handles downloading of the file from local storage.
    - delete_file()
      > Handles deletion of the file from local storage.
    - delete_all_files()
      > Handles deletion of all files from local storage.
  - S3StorageProvider
    > class · line 110
    - sanitize_tag_value()
      > Only include S3 allowed characters.
    - upload_file()
      > Handles uploading of the file to S3 storage.
    - get_file()
      > Handles downloading of the file from S3 storage.
    - delete_file()
      > Handles deletion of the file from S3 storage.
    - delete_all_files()
      > Handles deletion of all files from S3 storage.
    - _extract_s3_key()
    - _get_local_file_path()
  - GCSStorageProvider
    > class · line 219
    - upload_file()
      > Handles uploading of the file to GCS storage.
    - get_file()
      > Handles downloading of the file from GCS storage.
    - delete_file()
      > Handles deletion of the file from GCS storage.
    - delete_all_files()
      > Handles deletion of all files from GCS storage.
  - AzureStorageProvider
    > class · line 283
    - upload_file()
      > Handles uploading of the file to Azure Blob Storage.
    - get_file()
      > Handles downloading of the file from Azure Blob Storage.
    - delete_file()
      > Handles deletion of the file from Azure Blob Storage.
    - delete_all_files()
      > Handles deletion of all files from Azure Blob Storage.
  - get_storage_provider()
    > function · line 346
- open_webui/migrations/util.py
  open-webui-main/backend/open_webui/migrations/util.py · 21 lines
  - get_existing_tables()
    > Return table names already present in the database.
  - get_revision_id()
    > Generate a short random revision identifier.
- open_webui/migrations/env.py
  open-webui-main/backend/open_webui/migrations/env.py · 117 lines
  - run_migrations_offline()
    > Execute Alembic migrations in offline mode (outputs raw SQL DDL).
  - run_migrations_online()
    > Execute migrations against a live database connection.
  - _get_engine_connectable()
    > Build the database engine based on target URL and authentication credentials.
- open_webui/static/loader.js
  open-webui-main/backend/open_webui/static/loader.js · 1 lines

## Open Webui Main / Backend / Open Webui
8 files · 146 symbols · open-webui-main/backend/open_webui/
[Related: Open Webui / Utils]
[Related: Routers]
[Related: Models]
- env.py #focal
  open-webui-main/backend/open_webui/env.py · 1347 lines
  - JSONFormatter
    > Format log records as single-line JSON objects for structured logging.
    - format()
  - parse_section()
    > function · line 160
  - _build_ssl_context_from_file()
    > Create an SSLContext from a CA bundle file, or None if invalid.
  - _parse_ssl_env()
    > Parse an SSL env var into a bool or SSLContext.
  - _int_env()
    > function · line 1212
- config.py
  open-webui-main/backend/open_webui/config.py · 3639 lines
  - load_oauth_providers()
    > function · line 2937
  - EndpointFilter
    > class · line 58
    - filter()
  - BannerModel
    > class · line 2328
  - seed_registered_defaults()
    > function · line 45
  - async_reset_config()
    > function · line 54
  - run_migrations()
    > function · line 69
  - import_legacy_config_json()
    > Migrate legacy config.json → database on first run.
  - validate_cors_origin()
    > function · line 2285
  - reauthentication_seconds()
    > function · line 2712
  - oauth_client_kwargs()
    > function · line 2920
  - _resolve_ollama_base_url()
    > If the default Ollama port (11434) is unreachable, try the fallback port (12434).
- constants.py
  open-webui-main/backend/open_webui/constants.py · 152 lines
  - MESSAGES
    > class · line 26
  - WEBHOOK_MESSAGES
    > class · line 32
  - ERROR_MESSAGES
    > class · line 37
  - TASKS
    > class · line 138
  - _error_message()
    > function · line 16
- events.py
  open-webui-main/backend/open_webui/events.py · 1452 lines
  - EventDefinition
    > class · line 44
    - defaults()
  - EventDefinitions
    > class · line 61
  - Event
    > class · line 1057
    - model_dump()
  - WebhookEventSink
    > class · line 1202
    - handle_event()
  - NotificationEventSink
    > class · line 1216
    - handle_event()
  - SocketSessionEventSink
    > class · line 1222
    - handle_event()
  - EventFunctionSink
    > class · line 1338
    - handle_event()
  - get_event_catalog()
    > function · line 809
  - normalize_event_webhook()
    > function · line 838
  - normalize_event_targets()
    > function · line 871
  - event_filter_matches()
    > function · line 898
  - event_user_ids()
    > function · line 912
  - … (+19 more)
- runs.py
  open-webui-main/backend/open_webui/runs.py · 404 lines
  - get_response_streams_by_chat_id()
    > function · line 300
  - redis_run_command_listener()
    > function · line 34
  - redis_run_heartbeat()
    > function · line 75
  - redis_save_run()
    > function · line 92
  - redis_cleanup_run()
    > function · line 101
  - redis_list_runs()
    > function · line 112
  - redis_send_command()
    > function · line 135
  - cleanup_run()
    > Remove a completed or canceled run from the global `runs` dictionary.
  - create_run()
    > Start a coroutine as a run and add it to the global runs dictionary.
  - list_runs()
    > List all currently active run IDs.
  - list_run_ids_by_item_id()
    > List all runs associated with a specific ID.
  - save_response_stream()
    > Save a snapshot and return its byte size; zero means it needs to be retried.
  - … (+7 more)
- __init__.py
  open-webui-main/backend/open_webui/__init__.py · 139 lines
  - version_callback()
    > function · line 19
  - main()
    > function · line 31
  - serve()
    > function · line 38
  - dev()
    > function · line 98
  - reset()
    > Issue a one-time recovery ticket after the operator verifies the user's identity.
- main.py
  open-webui-main/backend/open_webui/main.py · 3362 lines
  - GET /api/models
  - GET /api/v1/models
  - GET /api/models/base
  - POST /api/models/unload
  - POST /api/embeddings
  - POST /api/v1/embeddings
  - chat_completion()
    > function · line 1100
  - SPAStaticFiles
    > class · line 349
    - get_response()
    - file_response()
  - CORSStaticFiles
    > class · line 379
    - get_response()
  - ModelUnloadForm
    > class · line 952
  - EventWebhookForm
    > class · line 2706
  - EventWebhookUpdateForm
    > class · line 2714
  - periodic_malloc_trim()
    > Return freed memory that glibc still holds to the OS.
  - emit_chat_list_event()
    > function · line 339
  - lifespan()
    > function · line 411
  - recurrence_timeout_handler()
    > function · line 623
  - initialize_runtime_config()
    > function · line 690
  - get_models()
    > function · line 872
  - … (+42 more)
- functions.py
  open-webui-main/backend/open_webui/functions.py · 338 lines
  - generate_function_chat_completion()
    > function · line 153
  - get_function_module_by_id()
    > function · line 52
  - get_function_models()
    > function · line 71

## Open Webui Main / Backend / Open Webui
5 files · 139 symbols · open-webui-main/backend/open_webui/
[Related: Models]
[Related: Open Webui Main / Backend / Open Webui]
[Related: Open Webui / Utils]
- retrieval/utils.py
  open-webui-main/backend/open_webui/retrieval/utils.py · 1979 lines
  - RerankCompressor
    > class · line 1921
    - acompress_documents()
  - is_youtube_url()
    > function · line 68
  - is_media_content_type()
    > function · line 73
  - get_loader()
    > function · line 79
  - build_loader_from_config()
    > Build a document loader with the shared retrieval settings.
  - get_content_from_url()
    > function · line 169
  - query_doc()
    > function · line 321
  - get_doc()
    > function · line 335
  - get_enriched_texts()
    > function · line 349
  - query_doc_with_native_hybrid_search()
    > function · line 423
  - query_doc_with_hybrid_search()
    > function · line 486
  - merge_get_results()
    > function · line 582
  - … (+33 more)
- retrieval/external.py
  open-webui-main/backend/open_webui/retrieval/external.py · 698 lines
  - get_vector_store_ids()
    > Store IDs a text-search source covers; older sources keep a single ID in `name`.
  - list_openai_vector_stores()
    > List the vector stores a connection can search, as {id, name, description}.
  - is_virtual_knowledge_id()
    > function · line 487
  - get_virtual_knowledge()
    > function · line 556
  - has_virtual_knowledge_access()
    > function · line 565
  - list_virtual_knowledge()
    > Stores of every connection listing them that the user can read; no user_id means no filtering.
  - retrieve_external_knowledge()
    > function · line 610
  - retrieve_external_knowledge_for_connection()
    > function · line 629
  - _get_external_connection()
    > function · line 27
  - _get_path()
    > function · line 32
  - _normalize_result()
    > function · line 44
  - _source_config()
    > function · line 82
  - … (+14 more)
- utils/runtimes/__init__.py
  open-webui-main/backend/open_webui/utils/runtimes/__init__.py · 627 lines
  - _Stream
    > class · line 468
    - read()
  - Reach
    > class · line 563
    - port_for()
    - disconnect()
    - drop()
    - _conn()
    - _pipe()
  - models_dir()
    > function · line 47
  - url()
    > function · line 55
  - list_runtimes()
    > function · line 59
  - get_runtime()
    > function · line 63
  - save_runtime()
    > function · line 70
  - update_state()
    > function · line 75
  - probe()
    > function · line 81
  - describe_system()
    > function · line 86
  - offers()
    > function · line 104
  - emit_step()
    > function · line 133
  - … (+24 more)
- utils/videos/connections.py
  open-webui-main/backend/open_webui/utils/videos/connections.py · 259 lines
  > Video connections: the configured backends that built-in video generation runs on.
  - get_video_connection_provider()
    > The API a connection speaks: the admin's choice, else OpenRouter when the URL is OpenRouter's.
  - normalize_video_connection()
    > Validate a video connection and fill in defaults. Raises ValueError on invalid input.
  - get_video_connection_models()
    > The models a connection serves, with video models marked (``video``). OpenRouter lists its video
  - get_synced_video_models()
    > The video models a connection with no model IDs offers, listed live so new ones appear on their own.
  - get_video_models()
    > Video models the user may use, across enabled connections. Each carries its connection for internal use.
  - get_requested_video_model()
    > function · line 217
  - resolve_video_model()
    > Pick the connection and model to run a request on.
- retrieval/splitters.py
  open-webui-main/backend/open_webui/retrieval/splitters.py · 203 lines
  > Text splitters matching the langchain-text-splitters behaviour Open WebUI used before dropping LangChain.
  - TextSplitter
    > class · line 12
    - split_text()
    - split_documents()
  - RecursiveCharacterTextSplitter
    > class · line 44
    - split_text()
    - _split_text()
    - _merge_splits()
  - TokenTextSplitter
    > class · line 105
    - split_text()
  - MarkdownHeaderTextSplitter
    > class · line 132
    - split_text()
    - _aggregate_lines()

## Open Webui Main / Backend / Open Webui
9 files · 202 symbols · open-webui-main/backend/open_webui/
[Related: Open Webui / Utils]
[Related: Models]
[Related: Routers]
- utils/images/connections.py
  open-webui-main/backend/open_webui/utils/images/connections.py · 565 lines
  > Image connections: the configured backends that built-in image generation and editing run on.
  - get_image_model_ref()
    > function · line 47
  - normalize_image_connection()
    > Validate an image connection and fill in defaults. Raises ValueError on invalid input.
  - get_image_connection_capabilities()
    > What a connection's models can do: what its type supports (ComfyUI needs the matching
  - get_openai_connection_models()
    > The models an OpenAI compatible connection serves. LiteLLM also reports each one's mode and endpoints,
  - get_synced_image_models()
    > The image models an OpenAI compatible connection with no model IDs offers, listed live so new ones
  - get_image_models()
    > Image models the user may use, across enabled connections. Each carries its connection for internal use.
  - get_requested_model()
    > The model a chat asked for: the user's pick, else the chat model's default.
  - get_requested_image_model()
    > function · line 314
  - resolve_image_model()
    > Pick the connection and model to run a request on.
  - migrate_legacy_image_config()
    > Turn the single generation and edit engine settings into image connections, once.
  - _json_object()
    > function · line 51
  - _workflow()
    > function · line 64
  - … (+4 more)
- utils/mcp/client.py
  open-webui-main/backend/open_webui/utils/mcp/client.py · 395 lines
  - OAuthTokenAuth
    > Resolve current credentials per request and recover from a rejected token.
    - async_auth_flow()
  - MCPClient
    > class · line 83
    - elicit()
    - connect()
    - run_session()
    - list_tool_specs()
    - call_tool_raw()
    - call_tool()
    - normalize_tool_result()
    - read_ui_resource()
    - … (+4 more)
  - create_httpx_client()
    > Create the httpx2 AsyncClient that carries MCP traffic.
  - tool_visible_to()
    > function · line 390
- utils/mcp/apps.py
  open-webui-main/backend/open_webui/utils/mcp/apps.py · 80 lines
  > MCP app result data and sandbox policy.
  - MCPAppResult
    > class · line 16
  - app_binding()
    > function · line 21
  - verify_app_binding()
    > function · line 29
  - ui_metadata()
    > function · line 33
  - ui_resource_uri()
    > function · line 39
  - app_csp()
    > function · line 47
- tools/builtin.py
  open-webui-main/backend/open_webui/tools/builtin.py · 5812 lines
  > Built-in tools for Open WebUI.
  - TodoItem
    > class · line 4374
  - ModelFields
    > class · line 4462
  - ToolFields
    > class · line 4595
  - AutomationPromptForm
    > class · line 4694
  - AutomationCodeForm
    > class · line 4700
  - AutomationFields
    > class · line 4758
  - TaskFields
    > class · line 5291
  - CalendarEventFields
    > class · line 5661
  - notify()
    > Send a notification to the user's configured notification target.
  - get_current_timestamp()
    > Get the current Unix timestamp, optionally adjusted by days, weeks, months, or years.
  - search_web()
    > Search the public web for information. Best for current events, external references,
  - fetch_url()
    > Fetch and extract the main text content from a web page URL.
  - … (+72 more)
- tools/knowledge_fs.py
  open-webui-main/backend/open_webui/tools/knowledge_fs.py · 1247 lines
  > Knowledge Base Filesystem Interface.
  - MatchBudgetExceeded
    > A tool call spent its whole matching budget, so the caller reports it.
  - MatchBudget
    > Matching time remaining, counted only inside search() so awaits do not consume it.
  - match_budget()
    > Bound the matching time of one tool call rather than of each search it runs.
  - is_regex_pattern()
    > Detect if a pattern looks like regex (|, .*, .+, \d, \w, \s, escaped metacharacters, (...)).
  - normalize_regex()
    > Normalize POSIX BRE patterns to Python regex (\| → |).
  - build_span_matcher()
    > Yield non-empty, non-overlapping character spans against the original text.
  - build_matcher()
    > Build a matcher function. Returns (match_fn, error_str_or_None).
  - kb_exec()
    > Run a filesystem command against the knowledge base.
  - _compile_search_regex()
    > function · line 89
  - _parse_pipeline()
    > Split command on pipes, then tokenize each segment.
  - _extract_flags()
    > Extract single-char flags (e.g. -i, -l, -c, -n, -la) from tokens.
  - _extract_numeric_flag()
    > Extract a numeric flag like -20 from tokens. Returns (number, remaining).
  - … (+26 more)
- utils/images/comfyui.py
  open-webui-main/backend/open_webui/utils/images/comfyui.py · 378 lines
  - ComfyUINodeInput
    > class · line 143
  - ComfyUIWorkflow
    > class · line 150
  - ComfyUICreateImageForm
    > class · line 155
  - ComfyUIEditImageForm
    > class · line 248
  - ComfyUICreateVideoForm
    > class · line 289
  - queue_prompt()
    > function · line 19
  - get_image()
    > function · line 38
  - get_image_url()
    > function · line 52
  - get_history()
    > function · line 59
  - comfyui_upload_image()
    > function · line 124
  - comfyui_create_image()
    > function · line 220
  - comfyui_edit_image()
    > function · line 261
  - … (+6 more)
- tools/visualizations.py
  open-webui-main/backend/open_webui/tools/visualizations.py · 72 lines
  > The visualization tool validates source; only the isolated browser frame executes it.
  - render_visualization()
    > Render an interactive visualization inline in chat.
- utils/mcp/tether.py
  open-webui-main/backend/open_webui/utils/mcp/tether.py · 188 lines
  > MCP transports over Tether. Commands, endpoints and credentials stay on the device.
  - Target
    > class · line 16
    - check()
  - ResponseStream
    > class · line 48
    - aclose()
  - MCPRelayClient
    > class · line 63
    - _open()
  - TetherHTTPTransport
    > class · line 76
    - handle_async_request()
    - aclose()
  - read_stdio()
    > function · line 106
  - stdio_transport()
    > function · line 131
  - tether_transport()
    > function · line 173
- tools/__init__.py
  open-webui-main/backend/open_webui/tools/__init__.py · 7 lines
  > Open WebUI Tools Package.

## Open Webui Main / Backend / Open Webui
17 files · 366 symbols · open-webui-main/backend/open_webui/
[Related: Models]
[Related: Open Webui / Utils]
[Related: Open Webui Main / Backend / Open Webui]
- socket/main.py
  open-webui-main/backend/open_webui/socket/main.py · 2218 lines
  - JSONOnlyPacket
    > Packet class for JSON-serializable payloads only, skipping python-socketio's per-emit binary scan.
    - reconstruct_binary()
      > Normalize client attachments to int lists, the form the Yjs handlers store and apply.
  - ItemAccess
    > class · line 824
  - get_room_sid_map()
    > Return this process's Socket.IO sid map for a room, without copying it.
  - get_session_pool_batches()
    > All session pool entries, in bounded batches for the Redis backing; a room narrows Redis to its own sessions.
  - publish_chat_presence()
    > function · line 265
  - publish_room_presence()
    > function · line 306
  - publish_note_presence()
    > function · line 313
  - publish_canvas_presence()
    > Tell everyone on a canvas who has it open. Call with the document locked, so the newest list arrives last.
  - remove_document_session()
    > function · line 372
  - periodic_session_pool_cleanup()
    > Reap orphaned SESSION_POOL entries that missed heartbeats (e.g. crashed instance).
  - periodic_usage_pool_cleanup()
    > function · line 444
  - get_models_in_use()
    > function · line 498
  - … (+53 more)
- utils/machines/__init__.py
  open-webui-main/backend/open_webui/utils/machines/__init__.py · 1162 lines
  > Shared routing helpers for admin-configured terminal servers.
  - MachineError
    > class · line 97
  - MissingMachineContext
    > class · line 347
  - machine_id_of()
    > The machine id in a dict, under its current or former key. A present current key wins, even when empty.
  - normalize_machine_id()
    > Move a former `terminal_id` onto `machine_id`, in place, and return the dict.
  - is_machine()
    > For owned_by, skill source and access grant type values.
  - normalize_machine_type()
    > function · line 65
  - is_machine_ref()
    > A 'machine:' (or former 'terminal:') skill or tool id.
  - strip_machine_prefix()
    > function · line 74
  - automation_machine_of()
    > An automation's machine settings, stored under `machine` (formerly `terminal`).
  - get_machine_client()
    > Return an aiohttp-like client for any machine URL.
  - notify_machines_changed()
    > Tell these users' open pages that their machines changed.
  - is_terminal_orchestrator()
    > function · line 126
  - … (+42 more)
- utils/machines/managed.py
  open-webui-main/backend/open_webui/utils/machines/managed.py · 649 lines
  > Machines Open WebUI installs Open Terminal on itself: over SSH, or on this computer.
  - Tunnel
    > The socket Open WebUI talks to: the local end of an SSH tunnel, or (conn None) Open Terminal's own socket.
    - alive()
    - close()
  - Tunnels
    > class · line 264
    - socket_for()
    - drop()
    - _opened()
    - _replace()
    - _open()
  - _Operation
    > Supports `await op` and `async with op`, like aiohttp's own request objects.
  - MachineClient
    > class · line 351
    - request()
    - ws_connect()
    - closed()
    - close()
    - _session()
    - _reset()
    - _url()
    - _request()
    - … (+1 more)
  - describe()
    > Turn failures into something an admin can act on.
  - new_id()
    > function · line 64
  - requested_version()
    > Normalize the admin's choice: 'latest' (default) or an exact version no older than the minimum.
  - clean_start_dir()
    > Where terminal sessions start. Empty means the default (home over SSH).
  - clean_flags()
    > Extra flags for `open-terminal run`, quoted for the shell. Open WebUI sets the socket and the key itself.
  - install_args()
    > Arguments for `open-terminal install-deps`: the dependency sets it knows by name, then apt packages.
  - render()
    > function · line 110
  - kind()
    > function · line 122
  - … (+17 more)
- socket/utils.py
  open-webui-main/backend/open_webui/socket/utils.py · 464 lines
  > Redis-backed distributed data structures for WebSocket state management.
  - RedisLock
    > Distributed lock backed by a Redis SET with NX/EX semantics.
    - aquire_lock()
    - renew_lock()
    - release_lock()
  - RedisDict
    > class · line 78
    - keys()
    - values()
    - items()
    - scan_batches()
      > Yield lists of (key, value) pairs via incremental HSCAN; a field may repeat across batches.
    - get_many()
      > Values of fields in one HMGET, None where missing; no keys returns () (HMGET rejects an empty field list).
    - delete_many()
      > Delete fields in one HDEL; no keys is a no-op (HDEL rejects an empty field list).
    - set()
    - get()
    - … (+3 more)
  - CachedRedisDict
    > Per-worker cache of a Redis hash, refetched on signature change (checked at most once per REFRESH_TTL).
    - set()
    - clear()
    - delete_many()
    - keys()
    - values()
    - items()
    - _refresh_cache()
  - YdocManager
    > class · line 288
    - lock()
    - append_to_updates()
    - count_documents_for_user()
      > Number of documents this session currently participates in.
    - get_updates()
    - document_exists()
    - get_users()
    - add_user()
    - remove_user()
    - … (+4 more)
- socket/apps.py
  open-webui-main/backend/open_webui/socket/apps.py · 447 lines
  > Outbound app sockets. Each WebUI worker owns its own authenticated connections.
  - JSON
    > class · line 37
    - dumps()
  - JSONPacket
    > class · line 45
    - decode()
  - AppHistoryRequest
    > class · line 54
  - AppConnection
    > class · line 66
    - open()
    - verify_connection()
    - request()
    - close()
  - AppConnections
    > class · line 275
    - start()
    - maintain()
    - reconcile()
    - refresh()
    - remove()
    - connect()
    - send()
    - status()
    - … (+1 more)
  - connection_config()
    > function · line 62
  - execute_request()
    > function · line 243
- utils/machines/ssh.py
  open-webui-main/backend/open_webui/utils/machines/ssh.py · 276 lines
  > SSH machines: keys, host-key pinning, running scripts and opening tunnels over SSH.
  - _Process
    > class · line 214
    - lines()
    - wait()
    - close()
  - SSHHost
    > Runs a machine's scripts over SSH (see managed.open_host).
    - start()
    - sh()
    - valid_root()
    - transport()
  - new_keypair()
    > Create a machine id and an ed25519 key for it. Returns (id, public key line).
  - machine_key()
    > function · line 68
  - attach_secret()
    > function · line 75
  - delete_secret()
    > function · line 82
  - probe_host_key()
    > Fetch the host key without logging in. Returns (public key line, SHA256 fingerprint).
  - connect()
    > function · line 106
  - sh()
    > Run a POSIX script on the machine under the user's login shell.
  - install_public_key()
    > Log in once with a password or a key the machine already trusts, add our key, and prove it works.
  - detect_transport()
    > 'streamlocal' if sshd forwards to Unix sockets, else 'stdio' (`open-terminal bridge` over exec).
  - open_tunnel()
    > Make sure Open Terminal runs, then expose its socket at `path` here. Returns (conn, server).
  - … (+4 more)
- utils/machines/tunnel.py
  open-webui-main/backend/open_webui/utils/machines/tunnel.py · 248 lines
  > A tunnel to a machine, so programs on it reach Open WebUI at a local address.
  - Tunnel
    > class · line 55
    - send()
    - run()
    - answer()
      > Answer one request from the machine with Open WebUI's own app.
  - encode()
    > function · line 38
  - decode()
    > function · line 45
  - get_tunnel()
    > The open tunnel to the chat's machine, opening one if needed; None when the machine has none.
- utils/machines/local.py
  open-webui-main/backend/open_webui/utils/machines/local.py · 119 lines
  > Local machines: Open Terminal on the server Open WebUI runs on (experimental, opt-in).
  - _Process
    > class · line 52
    - lines()
    - wait()
    - close()
  - LocalHost
    > Runs a machine's scripts on this computer (see managed.open_host).
    - start()
    - sh()
    - valid_root()
    - transport()
  - root_for()
    > function · line 34
  - default_start_dir()
    > Where sessions start, like Open WebUI Computer: your project, not Open WebUI's own files.
- socket/comments.py
  open-webui-main/backend/open_webui/socket/comments.py · 94 lines
  > Small, authorized subscriptions on the existing Socket.IO server.
  - comment_room()
    > function · line 12
  - comment_connection()
    > function · line 16
  - register_comment_events()
    > function · line 21
  - revalidate_comment_subscription()
    > function · line 66
- socket/encryption.py
  open-webui-main/backend/open_webui/socket/encryption.py · 440 lines
  > Volatile packet relay. Only account bindings and liveness enter coordination storage.
  - Rejected
    > class · line 32
  - Registry
    > class · line 51
    - key()
    - transaction()
    - save()
  - Relay
    > class · line 105
    - authorize()
    - view()
    - invite()
    - deliver()
    - close()
    - eligible_users()
    - prune()
    - remove()
    - … (+9 more)
  - require()
    > function · line 36
  - packet()
    > function · line 41
- utils/telemetry/metrics.py
  open-webui-main/backend/open_webui/utils/telemetry/metrics.py · 256 lines
  > OpenTelemetry metrics bootstrap for Open WebUI.
  - setup_metrics()
    > Attach OTel metrics middleware to *app* and initialise provider.
  - _count_total_users()
    > Return the total number of registered users (sync).
  - _count_active_users()
    > Return the number of users active within the last 3 minutes (sync).
  - _count_users_active_today()
    > Return the number of users active since midnight today (sync).
  - _build_meter_provider()
    > Return a configured MeterProvider.
- utils/telemetry/instrumentors.py
  open-webui-main/backend/open_webui/utils/telemetry/instrumentors.py · 203 lines
  - Instrumentor
    > Instrument OT
    - instrumentation_dependencies()
    - _instrument()
    - _uninstrument()
  - requests_hook()
    > Http Request Hook
  - response_hook()
    > HTTP Response Hook
  - redis_request_hook()
    > Redis Request Hook
  - httpx_request_hook()
    > HTTPX Request Hook
  - httpx_response_hook()
    > HTTPX Response Hook
  - httpx_async_request_hook()
    > Async Request Hook
  - httpx_async_response_hook()
    > Async Response Hook
  - aiohttp_request_hook()
    > Aiohttp Request Hook
  - aiohttp_response_hook()
    > Aiohttp Response Hook
- socket/redis_room_channels.py
  open-webui-main/backend/open_webui/socket/redis_room_channels.py · 166 lines
  > Per-room redis channels let instances skip the decode and packet encode for rooms with no local members.
  - AsyncRedisRoomChannelManager
    > class · line 9
    - basic_enter_room()
    - basic_leave_room()
    - connect()
    - enter_room()
    - _room_channel()
    - _wait_for_rooms()
    - _publish()
    - _sync_rooms()
    - … (+3 more)
- utils/telemetry/setup.py
  open-webui-main/backend/open_webui/utils/telemetry/setup.py · 58 lines
  - setup()
    > function · line 27
- utils/telemetry/logs.py
  open-webui-main/backend/open_webui/utils/telemetry/logs.py · 55 lines
  - setup_logging()
    > function · line 25
- utils/telemetry/constants.py
  open-webui-main/backend/open_webui/utils/telemetry/constants.py · 50 lines
  - SpanAttributes
    > Span attribute keys used by the telemetry instrumentors.
- utils/telemetry/__init__.py
  open-webui-main/backend/open_webui/utils/telemetry/__init__.py · 1 lines

## Open Webui Main / Backend / Open Webui
35 files · 221 symbols · open-webui-main/backend/open_webui/
[Related: Models]
[Related: Open Webui / Utils]
[Related: Open Webui Main / Backend / Open Webui]
- utils/access_control/__init__.py
  open-webui-main/backend/open_webui/utils/access_control/__init__.py · 471 lines
  - fill_missing_permissions()
    > Recursively fills in missing properties in the permissions dictionary
  - combine_permissions()
    > Combine permissions from multiple groups by taking the most permissive value.
  - get_permissions()
    > Get all permissions for a user by combining the permissions of all groups the user is a member of.
  - has_permission()
    > Check if a user has a specific permission by checking the group permissions
  - has_access()
    > Check if a user has the specified permission using an in-memory access_grants list.
  - has_connection_access()
    > Check if a user can access a server connection (tool server, terminal, etc.)
  - migrate_access_control()
    > Auto-migrate a config dict in-place from legacy access_control dict to access_grants list.
  - filter_allowed_access_grants()
    > Filter initial sharing by the resource policy when creating an item.
  - validate_access_grants()
    > Reject unauthorized sharing changes before replacing any stored grants.
  - get_model_info()
    > The saved model for an id, skipping a preset hidden by a base model with the same id.
  - has_base_model_access()
    > Walk the ``base_model_id`` chain and verify the caller has read access
  - check_model_access()
    > Enforce per-model read access for the given user.
- utils/access_control/folders.py
  open-webui-main/backend/open_webui/utils/access_control/folders.py · 84 lines
  - has_folder_access()
    > Check if user has access to folder directly or via ancestor inheritance.
  - has_folder_write_access()
    > Check write access on the folder with this id; False if no such folder exists.
  - accessible_folder_ids()
    > Select of the folders has_folder_access allows, for filtering lists in SQL.
  - resource_folder_filter()
    > Condition for resources in this folder; 'none' means in no folder the user can open.
  - has_folder_move_access()
    > Only the owner may reorganize another user's chat or note within the same folder tree.
- retrieval/loaders/base.py
  open-webui-main/backend/open_webui/retrieval/loaders/base.py · 26 lines
  - Document
    > class · line 8
  - BaseLoader
    > class · line 13
    - lazy_load()
    - load()
    - alazy_load()
    - aload()
- utils/access_control/files.py
  open-webui-main/backend/open_webui/utils/access_control/files.py · 289 lines
  - get_note_file_ids()
    > function · line 27
  - has_access_to_note_files()
    > Check the editor's read access to newly attached files.
  - has_access_to_file()
    > Check if a user has the specified access to a file through any of:
  - get_accessible_folder_files()
    > Filter folder.data('files') entries to those the caller can read.
  - can_read_all_folder_files()
    > function · line 263
  - get_owner_accessible_folder_files()
    > Return the folder entries its owner can still delegate.
- utils/access_control/notes.py
  open-webui-main/backend/open_webui/utils/access_control/notes.py · 19 lines
  - has_note_access()
    > Owner, a direct grant, or the same permission on the note's folder.
- utils/access_control/tasks.py
  open-webui-main/backend/open_webui/utils/access_control/tasks.py · 53 lines
  - has_task_access()
    > A task is open to whoever has the same access to its folder.
  - folder_user_ids()
    > Everyone with this access to the folder: its owner plus whoever its grants, and its parents', reach.
  - unassign_tasks_without_access()
    > Tasks keep only assignees who can still edit their folder.
- utils/access_control/canvases.py
  open-webui-main/backend/open_webui/utils/access_control/canvases.py · 19 lines
  - has_canvas_access()
    > Owner, a direct grant, or the same permission on the canvas's folder.
- utils/access_control/artifacts.py
  open-webui-main/backend/open_webui/utils/access_control/artifacts.py · 19 lines
  - has_artifact_access()
    > Owner, a direct grant, or the same permission on the artifact's folder.
- utils/agents/session.py
  open-webui-main/backend/open_webui/utils/agents/session.py · 120 lines
  > Read native conversation state from signed, server-persisted chat messages.
  - model_id()
    > function · line 13
  - instance_user_id_of()
    > The user whose machine instance an agent session ran on.
  - ensure_chat_selections()
    > function · line 26
  - get_session()
    > function · line 78
  - get_resume_point()
    > The native conversation to continue from `message_id`, whether later turns were added to it, and
  - _state()
    > function · line 47
  - _find()
    > The nearest saved native conversation above `message_id`.
- utils/agents/discovery.py
  open-webui-main/backend/open_webui/utils/agents/discovery.py · 80 lines
  > Models exposed by the selected Open Terminal environment.
  - model_controls()
    > function · line 9
  - get_models()
    > function · line 36
- utils/agents/__init__.py
  open-webui-main/backend/open_webui/utils/agents/__init__.py · 9 lines
  > Native coding agent support for Open Terminal environments.
  - reasoning_effort()
    > function · line 4
- retrieval/loaders/main.py
  open-webui-main/backend/open_webui/retrieval/loaders/main.py · 798 lines
  - ExcelLoader
    > class · line 110
    - load()
  - CSVLoaderWithSummary
    > class · line 171
    - load()
  - TikaLoader
    > class · line 200
    - load()
  - DoclingLoader
    > class · line 241
    - load()
  - Loader
    > class · line 357
    - load()
    - aload()
      > Async wrapper around `load`.
    - detect_text_encoding()
      > Detect the encoding of a text file with CJK-aware fallbacks.
    - _is_text_file()
    - _has_cjk_characters()
      > Check if decoded text contains a meaningful proportion of CJK characters.
    - _get_loader()
  - get_csv_summary()
    > function · line 140
- utils/agents/acp.py
  open-webui-main/backend/open_webui/utils/agents/acp.py · 266 lines
  > ACP v1 over the terminal's native JSONL carrier.
  - Client
    > class · line 10
    - send()
    - request()
  - answer_value()
    > function · line 33
  - elicit()
    > Present ACP's flat form schema through the existing ask-user card.
  - run()
    > function · line 93
- retrieval/loaders/youtube.py
  open-webui-main/backend/open_webui/retrieval/loaders/youtube.py · 199 lines
  - YoutubeTranscriptError
    > A YouTube transcript could not be retrieved.
  - _YoutubeProxySession
    > A session whose own proxies win over the environment's proxies.
    - merge_environment_settings()
  - YoutubeLoader
    > Load `YouTube` video transcripts.
    - load()
      > Load YouTube transcripts into `Document` objects.
    - aload()
      > Asynchronously load YouTube transcripts into `Document` objects.
  - _transcript_error_message()
    > function · line 37
  - _parse_video_id()
    > Parse a YouTube URL and return the video ID if valid, otherwise None.
- utils/access_control/automations.py
  open-webui-main/backend/open_webui/utils/access_control/automations.py · 35 lines
  - has_automation_access()
    > Owner, admin, a direct grant, or the same permission on the automation's folder.
  - can_manage_automation()
    > Sharing and deleting.
- retrieval/models/base_reranker.py
  open-webui-main/backend/open_webui/retrieval/models/base_reranker.py · 9 lines
  - BaseReranker
    > class · line 5
    - predict()
- retrieval/loaders/mineru.py
  open-webui-main/backend/open_webui/retrieval/loaders/mineru.py · 795 lines
  - MinerULoader
    > MinerU document parser loader supporting both Cloud API and Local API modes.
    - load()
      > Main entry point for loading and parsing the document.
    - _load_local_api()
      > Load document using Local API (synchronous).
    - _is_v1_api()
      > Detect MinerU 4.x, whose V1 API replaced the /file_parse endpoint of 3.x.
    - _is_tasks_api()
      > Detect MinerU 4.1, whose Tasks API replaced the upload and parse job routes of 4.0.
    - _load_v1_api()
      > Load document using the MinerU 4.x V1 API (asynchronous).
    - _load_tasks_api()
      > Load document using the MinerU 4.1 Tasks API (asynchronous).
    - _request_v1_api()
      > Send one request to the MinerU V1 API and raise an HTTPException on failure.
    - _load_cloud_api()
      > Load document using Cloud API (asynchronous).
    - … (+4 more)
  - page_texts()
    > List each page's text in reading order from MinerU's content list or middle JSON.
  - split_pages()
    > Split the markdown where each page's first matching text begins, or keep it whole.
- retrieval/loaders/mistral.py
  open-webui-main/backend/open_webui/retrieval/loaders/mistral.py · 416 lines
  - MistralLoader
    > Enhanced Mistral OCR loader.
    - load()
      > Executes the full OCR workflow: upload, get URL, process OCR, delete file.
    - _debug_log()
      > PERFORMANCE OPTIMIZATION: Conditional debug logging for performance.
    - _handle_response()
      > Checks response status and returns JSON content.
    - _is_retryable_error()
      > ENHANCEMENT: Intelligent error classification for retry logic.
    - _retry_request_sync()
      > ENHANCEMENT: Synchronous retry logic with intelligent error classification.
    - _upload_file()
      > PERFORMANCE OPTIMIZATION: Enhanced file upload with streaming consideration.
    - _get_signed_url()
      > Retrieves a temporary signed URL for the uploaded file.
    - _process_ocr()
      > Sends the signed URL to the OCR endpoint for processing.
    - … (+3 more)
- retrieval/loaders/local.py
  open-webui-main/backend/open_webui/retrieval/loaders/local.py · 368 lines
  - TextLoader
    > class · line 17
    - load()
  - HTMLLoader
    > class · line 35
    - load()
  - DocxLoader
    > class · line 85
    - load()
  - PptxLoader
    > class · line 137
    - load()
  - EpubLoader
    > class · line 186
    - load()
  - OdtLoader
    > class · line 239
    - load()
  - MsgLoader
    > class · line 323
    - load()
  - DocumentIntelligenceLoader
    > class · line 345
    - load()
  - _docx_text()
    > function · line 63
  - _read_xml()
    > function · line 100
  - _pptx_text()
    > function · line 115
  - _html_body_text()
    > function · line 178
  - … (+3 more)
- utils/agents/output.py
  open-webui-main/backend/open_webui/utils/agents/output.py · 325 lines
  > Persist native agent output and approvals using WebUI chat messages.
  - Output
    > Use WebUI's persisted output cards; each item keeps the provider's own event in provider_data.
    - flush()
    - changes()
      > Record and return the stream events that bring the page up to date, or None if items moved.
    - save_stream()
      > Keep the copy a reloaded page reads in step with what was sent.
    - save()
    - running_from()
      > Where the steps still running begin, with the approvals asked for them.
    - can_steer()
      > Whether the agent is not writing or waiting for an answer, and has done something to leave in this reply.
    - continue_in()
      > End this reply and go on in the next one, with the steps still running.
    - text()
    - … (+2 more)
- utils/agents/runner.py
  open-webui-main/backend/open_webui/utils/agents/runner.py · 302 lines
  > Run native agent turns with terminal attachments and saved conversation state.
  - provider_runner()
    > function · line 57
  - steer_queued_messages()
    > Give the agent messages the user sends while it works; what it does next becomes their reply.
  - run()
    > function · line 121
- retrieval/loaders/datalab_marker.py
  open-webui-main/backend/open_webui/retrieval/loaders/datalab_marker.py · 247 lines
  - DatalabMarkerLoader
    > class · line 16
    - load()
    - _get_mime_type()
- utils/agents/codex.py
  open-webui-main/backend/open_webui/utils/agents/codex.py · 204 lines
  > Codex app-server client, adapted from Computer's native JSON-RPC runner.
  - CodexAppServer
    > class · line 8
    - start()
    - send()
    - request()
    - close()
    - _read()
  - run()
    > function · line 65
- utils/agents/transport.py
  open-webui-main/backend/open_webui/utils/agents/transport.py · 188 lines
  > Reconnectable carrier for native agent JSONL, through direct terminals or Tether.
  - MachineTransport
    > class · line 15
    - resolve()
    - request()
    - start()
    - raise_if_failed()
    - write()
    - read_messages()
    - close()
    - end_input()
    - … (+2 more)
- utils/agents/claude_code.py
  open-webui-main/backend/open_webui/utils/agents/claude_code.py · 184 lines
  > Claude's native stream-json/control protocol; message handling adapted from Computer.
  - run()
    > function · line 11
- retrieval/loaders/pdf.py
  open-webui-main/backend/open_webui/retrieval/loaders/pdf.py · 172 lines
  - _LimitExceeded
    > class · line 13
  - PDFLoader
    > class · line 17
    - lazy_load()
    - _text_op_chars()
    - _extract_page_text()
      > Extract a page's text, spending the PDF's remaining byte and character budget.
    - _merge_image_text()
    - _extract_images()
- utils/agents/pi.py
  open-webui-main/backend/open_webui/utils/agents/pi.py · 147 lines
  > Pi RPC turns; agent_settled, rather than agent_end, marks completion.
  - run()
    > function · line 11
- retrieval/loaders/paddleocr_vl.py
  open-webui-main/backend/open_webui/retrieval/loaders/paddleocr_vl.py · 128 lines
  - PaddleOCRVLLoader
    > Loader that uses PaddleOCR-vl API to extract text from PDF/images.
    - load()
- retrieval/loaders/microsoft_web_iq.py
  open-webui-main/backend/open_webui/retrieval/loaders/microsoft_web_iq.py · 109 lines
  - MicrosoftWebIQLoader
    > class · line 16
    - lazy_load()
    - _browse_url()
- retrieval/models/decisions.py
  open-webui-main/backend/open_webui/retrieval/models/decisions.py · 99 lines
  - DecisionsReranker
    > class · line 20
    - post()
    - choose()
      > One multiple-choice question over every passage, in first-stage order.
    - judge()
      > One yes/no question for one passage.
    - predict()
- … and 5 more files

## Versions
91 files · 214 symbols · open-webui-main/backend/open_webui/migrations/versions/
[Related: Open Webui Main / Backend]
[Related: Components]
- 3ff2c63645b8_reshape_config_to_per_key_rows.py
  open-webui-main/backend/open_webui/migrations/versions/3ff2c63645b8_reshape_config_to_per_key_rows.py · 585 lines
  > reshape config to per key rows
  - upgrade()
    > Reshape config from single-row JSON blob to per-key rows.
  - downgrade()
    > Restore preserved old single-row config table when available.
  - _walk_blob()
    > Recursively walk a nested config blob, preserving known config values.
- 5e7a2c9d4b13_move_chat_history_to_chat_message.py
  open-webui-main/backend/open_webui/migrations/versions/5e7a2c9d4b13_move_chat_history_to_chat_message.py · 375 lines
  > Keep chat messages only in chat_message rows
  - upgrade()
    > function · line 308
  - downgrade()
    > function · line 344
  - _recorded_timestamp()
    > function · line 67
  - _history_messages()
    > The chat's messages by id; a legacy message list becomes a chain, as the frontend reads it.
  - _message_columns()
    > The message columns taken from the blob, without output and usage.
  - _column_message()
    > The message a row reads back as, before its `data`.
  - _with_data()
    > The row plus `data`: every message key its columns would read back differently.
  - _without_nul()
    > function · line 138
  - _drop_saved_list_entries()
    > Old lists give an entry no id of its own although its row exists; its children move to that row.
  - _move_chat_history()
    > Save the messages the chat's blob holds as its rows, then drop them from the blob.
  - _chat_blob()
    > The stored chat as a dict; older versions saved some as a JSON string.
  - _blob_has_history()
    > function · line 267
  - … (+2 more)
- f1e2d3c4b5a6_add_access_grant_table.py
  open-webui-main/backend/open_webui/migrations/versions/f1e2d3c4b5a6_add_access_grant_table.py · 349 lines
  > Add access_grant table
  - upgrade()
    > function · line 28
  - downgrade()
    > function · line 226
- 374d2f66af06_add_prompt_history_table.py
  open-webui-main/backend/open_webui/migrations/versions/374d2f66af06_add_prompt_history_table.py · 263 lines
  > Add prompt history table
  - upgrade()
    > function · line 21
  - downgrade()
    > function · line 186
- b10670c03dd5_update_user_table.py
  open-webui-main/backend/open_webui/migrations/versions/b10670c03dd5_update_user_table.py · 260 lines
  > Update user table
  - upgrade()
    > function · line 140
  - downgrade()
    > function · line 219
  - _drop_sqlite_indexes_for_column()
    > SQLite requires manual removal of any user-created indexes referencing
  - _convert_column_to_json()
    > function · line 70
  - _convert_column_to_text()
    > function · line 110
- 8452d01d26d7_add_chat_message_table.py
  open-webui-main/backend/open_webui/migrations/versions/8452d01d26d7_add_chat_message_table.py · 227 lines
  > Add chat_message table
  - upgrade()
    > function · line 58
  - downgrade()
    > function · line 222
  - _flush_batch()
    > Insert a batch of messages, falling back to row-by-row on error.
- 9a1b2c3d4e5f_add_current_message_id_to_chat.py
  open-webui-main/backend/open_webui/migrations/versions/9a1b2c3d4e5f_add_current_message_id_to_chat.py · 220 lines
  > add current_message_id to chat
  - upgrade()
    > function · line 23
  - downgrade()
    > function · line 218
- 7e5b5dc7342b_init.py
  open-webui-main/backend/open_webui/migrations/versions/7e5b5dc7342b_init.py · 193 lines
  - upgrade()
    > function · line 182
  - downgrade()
    > function · line 190
- c1d2e3f4a5b6_add_shared_chat_table.py
  open-webui-main/backend/open_webui/migrations/versions/c1d2e3f4a5b6_add_shared_chat_table.py · 188 lines
  > Add shared_chat table and migrate existing shares
  - upgrade()
    > function · line 62
  - downgrade()
    > function · line 157
- 3e0e00844bb0_add_knowledge_file_table.py
  open-webui-main/backend/open_webui/migrations/versions/3e0e00844bb0_add_knowledge_file_table.py · 168 lines
  > Add knowledge_file table
  - upgrade()
    > function · line 26
  - downgrade()
    > function · line 131
- b7d4f1a2c960_add_resource_tag.py
  open-webui-main/backend/open_webui/migrations/versions/b7d4f1a2c960_add_resource_tag.py · 150 lines
  > Add resource_tag, one table linking tags to chats and notes in place of meta.tags, and note.folder_id.
  - upgrade()
    > function · line 80
  - downgrade()
    > function · line 129
  - _batches()
    > Rows of (id, user_id, meta) in id order, a batch at a time.
  - _tag_ids()
    > The list's usable tags, without the characters a JSON string can hold but a text column can't.
  - _set_meta()
    > Write a batch of {id: meta}.
- 37f288994c47_add_group_member_table.py
  open-webui-main/backend/open_webui/migrations/versions/37f288994c47_add_group_member_table.py · 145 lines
  > add_group_member_table
  - upgrade()
    > function · line 24
  - downgrade()
    > function · line 111
- 1af9b942657b_migrate_tags.py
  open-webui-main/backend/open_webui/migrations/versions/1af9b942657b_migrate_tags.py · 144 lines
  > Migrate tags
  - upgrade()
    > function · line 22
  - downgrade()
    > function · line 142
- 56359461a091_add_calendar_tables.py
  open-webui-main/backend/open_webui/migrations/versions/56359461a091_add_calendar_tables.py · 111 lines
  > add calendar tables
  - upgrade()
    > function · line 27
  - downgrade()
    > function · line 103
  - _index_exists()
    > Check if an index already exists on the given table.
- 2f1211949ecc_update_message_and_channel_member_table.py
  open-webui-main/backend/open_webui/migrations/versions/2f1211949ecc_update_message_and_channel_member_table.py · 108 lines
  > Update messages and channel member table
  - upgrade()
    > function · line 22
  - downgrade()
    > function · line 95
- 242a2047eae0_update_chat_table.py
  open-webui-main/backend/open_webui/migrations/versions/242a2047eae0_update_chat_table.py · 105 lines
  > Update chat table
  - upgrade()
    > function · line 21
  - downgrade()
    > function · line 78
- d8f2a6c41e7b_add_tasks.py
  open-webui-main/backend/open_webui/migrations/versions/d8f2a6c41e7b_add_tasks.py · 92 lines
  > add tasks
  - upgrade()
    > function · line 25
  - downgrade()
    > function · line 81
- 4de81c2a3af1_add_pinned_note_table.py
  open-webui-main/backend/open_webui/migrations/versions/4de81c2a3af1_add_pinned_note_table.py · 89 lines
  > add pinned_note table
  - upgrade()
    > function · line 29
  - downgrade()
    > function · line 73
- 68fed817af47_automation_triggers_and_actions.py
  open-webui-main/backend/open_webui/migrations/versions/68fed817af47_automation_triggers_and_actions.py · 88 lines
  > automation triggers and actions
  - to_new()
    > function · line 26
  - to_old()
    > The flat shape, or None for a code action, which the old shape can't hold.
  - upgrade()
    > function · line 66
  - downgrade()
    > function · line 76
- 90ef40d4714e_update_channel_and_channel_members_table.py
  open-webui-main/backend/open_webui/migrations/versions/90ef40d4714e_update_channel_and_channel_members_table.py · 88 lines
  > Update channel and channel members table
  - upgrade()
    > function · line 22
  - downgrade()
    > function · line 72
- 6a39f3d8e55c_add_knowledge_table.py
  open-webui-main/backend/open_webui/migrations/versions/6a39f3d8e55c_add_knowledge_table.py · 86 lines
  > Add knowledge table
  - upgrade()
    > function · line 21
  - downgrade()
    > function · line 84
- f0bd01a18a3d_add_unique_normalized_user_email_index.py
  open-webui-main/backend/open_webui/migrations/versions/f0bd01a18a3d_add_unique_normalized_user_email_index.py · 85 lines
  > add unique normalized user email index
  - upgrade()
    > function · line 59
  - downgrade()
    > function · line 78
  - _index_exists()
    > function · line 26
  - _duplicate_emails()
    > function · line 32
  - _create_index()
    > function · line 48
- 4ace53fd72c8_update_folder_table_datetime.py
  open-webui-main/backend/open_webui/migrations/versions/4ace53fd72c8_update_folder_table_datetime.py · 84 lines
  > Update folder table and change DateTime to BigInteger for timestamp fields
  - upgrade()
    > function · line 18
  - downgrade()
    > function · line 62
- 3ab32c4b8f59_update_tags.py
  open-webui-main/backend/open_webui/migrations/versions/3ab32c4b8f59_update_tags.py · 79 lines
  > Update tags
  - upgrade()
    > function · line 22
  - downgrade()
    > function · line 63
- 96798982c779_add_team_tables.py
  open-webui-main/backend/open_webui/migrations/versions/96798982c779_add_team_tables.py · 78 lines
  > add team tables
  - upgrade()
    > function · line 25
  - downgrade()
    > function · line 73
- c29facfe716b_update_file_table_path.py
  open-webui-main/backend/open_webui/migrations/versions/c29facfe716b_update_file_table_path.py · 77 lines
  > Update file table path
  - upgrade()
    > function · line 22
  - downgrade()
    > function · line 70
- d4e5f6a7b8c9_add_automation_tables.py
  open-webui-main/backend/open_webui/migrations/versions/d4e5f6a7b8c9_add_automation_tables.py · 76 lines
  > add automation tables
  - upgrade()
    > function · line 25
  - downgrade()
    > function · line 71
  - _index_exists()
    > Check if an index already exists on the given table (works for both SQLite and PostgreSQL).
- 461111b60977_add_missing_primary_keys_to_legacy_.py
  open-webui-main/backend/open_webui/migrations/versions/461111b60977_add_missing_primary_keys_to_legacy_.py · 75 lines
  > add missing primary keys to legacy peewee tables
  - upgrade()
    > function · line 40
  - downgrade()
    > function · line 72
- 3c9b0ca343fd_add_knowledge_directory_table.py
  open-webui-main/backend/open_webui/migrations/versions/3c9b0ca343fd_add_knowledge_directory_table.py · 73 lines
  > add knowledge_directory table
  - upgrade()
    > function · line 21
  - downgrade()
    > function · line 62
- 3781e22d8b01_update_message_table.py
  open-webui-main/backend/open_webui/migrations/versions/3781e22d8b01_update_message_table.py · 71 lines
  > Update message & channel tables
  - upgrade()
    > function · line 18
  - downgrade()
    > function · line 65
- … and 61 more files

## Models
44 files · 1329 symbols · open-webui-main/backend/open_webui/models/
[Related: Open Webui Main / Backend]
[Related: Open Webui / Utils]
[Related: Components]
- users.py
  open-webui-main/backend/open_webui/models/users.py · 1024 lines
  > User models, Pydantic schemas, and database access layer.
  - InterfaceTitleSettings
    > class · line 44
  - InterfaceImageCompressionSize
    > class · line 50
  - InterfaceFloatingActionButton
    > class · line 57
  - InterfaceSettings
    > Fields owned by the Interface settings panel; not the entire user UI dict.
    - _former_machine_keys()
  - UserSettings
    > class · line 144
  - User
    > One row per registered account — profile, role, and settings.
  - UserModel
    > class · line 194
    - normalize_variables()
    - _ensure_profile_image()
      > Assign a generated avatar when no profile image is provided.
  - UserStatusModel
    > class · line 248
  - ApiKey
    > class · line 254
  - ApiKeyModel
    > class · line 267
  - UpdateProfileForm
    > class · line 283
    - check_date_of_birth()
    - check_profile_image_url()
  - UserGroupIdsModel
    > class · line 303
  - … (+15 more)
- config.py
  open-webui-main/backend/open_webui/models/config.py · 408 lines
  > Database-backed configuration with per-key storage.
  - Config
    > Per-key config storage. Each row is one config key.
    - configure()
    - default_value()
    - persistent_enabled_for()
    - get()
      > Get a config value by key. Returns default if not set.
    - get_many()
      > Get multiple config values. Returns {key: value} for keys that exist.
    - get_namespace()
      > Get all config keys under a dotted namespace.
    - get_all()
      > Get all config as {key: value}.
    - upsert()
      > Upsert multiple config key-value pairs. Raises on failure.
    - … (+5 more)
  - _split_api_config_fragment()
    > function · line 63
  - _assign_path()
    > function · line 88
  - _json_value()
    > function · line 99
- access_grants.py
  open-webui-main/backend/open_webui/models/access_grants.py · 864 lines
  - AccessGrant
    > class · line 24
  - AccessGrantModel
    > class · line 47
  - AccessGrantResponse
    > Slim grant model for API responses — resource context is implicit from the parent.
    - from_grant()
  - AccessGrantsTable
    > class · line 338
    - grant_access()
      > Add a single access grant. Idempotent (ignores duplicates).
    - revoke_access()
      > Remove a single access grant.
    - revoke_all_access()
      > Remove all access grants for a resource.
    - set_access_control()
      > Replace all grants for a resource from an access_control JSON dict.
    - set_access_grants()
      > Replace all grants for a resource from a direct access_grants list.
    - replace_access_grants()
      > Replace grants in the caller's transaction without committing.
    - get_access_control()
      > Reconstruct the old-style access_control JSON dict from grants.
    - get_grants_by_resource()
      > Get all grants for a specific resource.
    - … (+10 more)
  - access_control_to_grants()
    > Convert an old-style access_control JSON dict to a flat list of grant dicts.
  - normalize_access_grants()
    > Normalize direct access_grants payloads from API forms.
  - has_public_read_access_grant()
    > Returns True when a direct grant list includes wildcard public-read.
  - has_public_write_access_grant()
    > Returns True when a direct grant list includes wildcard public-write.
  - has_anyone_read_access_grant()
    > Returns True when a direct grant list includes no-auth anyone-read.
  - has_user_access_grant()
    > Returns True when a direct grant list includes any non-wildcard user grant.
  - strip_user_access_grants()
    > Remove all non-wildcard user grants from the list.
  - strip_anyone_access_grants()
    > Remove no-auth anyone grants from the list.
  - … (+2 more)
- groups.py
  open-webui-main/backend/open_webui/models/groups.py · 742 lines
  - Group
    > class · line 36
  - GroupModel
    > class · line 58
  - GroupMember
    > class · line 77
  - GroupMemberModel
    > class · line 93
  - GroupResponse
    > class · line 104
  - GroupInfoResponse
    > class · line 108
  - GroupForm
    > class · line 119
    - validate_name()
    - validate_default_models()
  - UserIdsForm
    > class · line 150
  - GroupUpdateForm
    > class · line 154
  - GroupListResponse
    > class · line 158
  - GroupHierarchyError
    > class · line 163
  - GroupTable
    > class · line 281
    - insert_new_group()
    - get_all_groups()
    - get_group_by_name()
    - get_groups()
    - search_groups()
    - get_groups_by_member_id()
    - get_groups_by_member_ids()
    - get_ancestor_ids()
    - … (+15 more)
  - … (+9 more)
- chats.py
  open-webui-main/backend/open_webui/models/chats.py · 3239 lines
  > Chat models, forms, and database operations.
  - Chat
    > class · line 195
  - ChatModel
    > class · line 251
    - normalize_variables()
  - ChatFile
    > class · line 283
  - ChatFileModel
    > class · line 299
  - ChatForm
    > class · line 316
  - ChatImportForm
    > class · line 323
  - ChatsImportForm
    > class · line 332
  - ChatTitleForm
    > class · line 336
  - ChatResponse
    > class · line 340
    - normalize_variables()
  - ChatAccessResponse
    > class · line 366
  - ChatTitleIdResponse
    > class · line 372
  - SharedChatResponse
    > class · line 384
  - … (+18 more)
- folders.py
  open-webui-main/backend/open_webui/models/folders.py · 484 lines
  - Folder
    > class · line 20
  - FolderModel
    > class · line 36
  - FolderMetadataResponse
    > class · line 51
  - FolderNameIdResponse
    > class · line 55
  - FolderForm
    > class · line 91
  - FolderUpdateForm
    > class · line 99
  - FolderTable
    > class · line 106
    - insert_new_folder()
    - get_folder_by_id_and_user_id()
    - get_folder_by_id()
      > Fetch folder by ID only (no user_id filter). Used for shared access.
    - get_folders_by_ids()
    - get_shared_folder_ids_for_user()
      > Returns {folder_id: highest_permission} for folders shared with or by user.
    - get_children_folders_by_id_and_user_id()
    - get_folders_by_user_id()
    - get_folder_by_parent_id_and_user_id_and_name()
    - … (+9 more)
  - folder_status_ids()
    > The statuses this folder defines in meta.statuses, in order. Chats may also have none (null).
- files.py
  open-webui-main/backend/open_webui/models/files.py · 564 lines
  > File upload models, forms, and database operations.
  - File
    > class · line 18
  - FileModel
    > class · line 34
  - FileMeta
    > class · line 52
    - sanitize_meta()
      > Sanitize metadata fields to handle malformed legacy data.
  - FileModelResponse
    > class · line 77
  - FileMetadataResponse
    > class · line 92
  - FileListResponse
    > class · line 100
  - FileForm
    > class · line 105
  - FileUpdateForm
    > class · line 114
  - FilesTable
    > class · line 120
    - insert_new_file()
    - get_file_by_id()
      > Look up a file by its primary key.
    - get_file_by_id_and_user_id()
    - get_file_metadata_by_id()
    - get_file_status_by_id()
      > Read the processing status, and the error once failed, without loading the extracted content.
    - get_files()
    - count_files_by_user_id()
    - check_access_by_user_id()
    - … (+18 more)
- models.py
  open-webui-main/backend/open_webui/models/models.py · 845 lines
  - ModelControlOption
    > class · line 92
  - ModelControl
    > class · line 99
    - check_default()
  - ModelParams
    > Parameters for model inference (temperature, top_p, etc.).
  - ModelVoice
    > class · line 125
  - ModelSubagents
    > class · line 129
  - ModelAvatarAnimation
    > class · line 133
  - ModelAvatarGesture
    > class · line 138
  - ModelVoiceAvatar
    > class · line 143
    - discard_legacy_movement_settings()
    - unique_gestures()
  - ModelMeta
    > Metadata for a workspace model entry (profile, description, tags, capabilities).
    - check_image_url()
    - strip_knowledge_content()
    - normalize_tags()
  - Model
    > Workspace model entry — wraps an upstream LLM with custom params and metadata.
  - ModelModel
    > class · line 224
  - ModelUserResponse
    > class · line 245
  - … (+8 more)
- notifications.py
  open-webui-main/backend/open_webui/models/notifications.py · 194 lines
  > Persistent, per-recipient inbox activity. Writers never commit the caller's transaction.
  - Notification
    > class · line 14
  - NotificationData
    > class · line 50
  - ReminderData
    > class · line 54
  - ChatMentionData
    > class · line 58
  - TaskAssignedData
    > class · line 62
  - SystemData
    > class · line 66
  - emit_changes()
    > function · line 84
  - insert_notifications()
    > recipients maps user IDs to event types; the producer chooses the strongest reason.
  - delete_notifications()
    > function · line 158
  - update_notifications_read_at_by_resource_id()
    > function · line 170
  - delete_user_notifications()
    > function · line 191
- chat_messages.py
  open-webui-main/backend/open_webui/models/chat_messages.py · 1308 lines
  - ChatMessage
    > class · line 272
  - ChatMessageModel
    > class · line 325
    - normalize_done()
  - ChatMessageTable
    > class · line 357
    - upsert_message()
      > Insert a chat message or update the stored one.
    - insert_messages()
      > Add a new chat's messages in the caller's transaction.
    - get_message_by_id()
    - get_in_progress_chats()
      > Chats with a reply in progress, and whether it waits for an approval or answer.
    - get_chat_ids_with_pending_approval()
    - get_pending_message_metas()
      > The messages waiting to be answered after this reply.
    - has_queued_message()
      > Whether the user or another chat sent a message while this reply was still running.
    - get_messages_by_chat_id()
    - … (+28 more)
  - get_usage()
    > Extract and normalize usage from message data.
  - _normalize_timestamp()
    > Normalize and validate timestamp. Returns current time if invalid.
  - _timezone()
    > function · line 63
  - _token_columns()
    > Return (input_tokens, output_tokens) SQL column expressions.
  - _daily_usage_bucket()
    > Match Python's server-local day and legacy timestamp normalization in SQL.
  - _user_daily_bucket()
    > function · line 128
  - _extract_tool_names()
    > function · line 170
  - _user_tool_statements()
    > function · line 204
- knowledge.py
  open-webui-main/backend/open_webui/models/knowledge.py · 1277 lines
  - Knowledge
    > class · line 49
  - KnowledgeDirectory
    > class · line 64
  - KnowledgeModel
    > class · line 83
  - KnowledgeFile
    > class · line 100
  - KnowledgeFileModel
    > class · line 119
  - KnowledgeDirectoryModel
    > class · line 132
  - KnowledgeDirectoryForm
    > class · line 145
  - KnowledgeUserModel
    > class · line 151
  - KnowledgeResponse
    > class · line 156
  - KnowledgeUserResponse
    > class · line 160
  - KnowledgeMeta
    > class · line 164
  - KnowledgeForm
    > class · line 169
  - … (+4 more)
- channels.py
  open-webui-main/backend/open_webui/models/channels.py · 1106 lines
  - Channel
    > class · line 40
  - ChannelModel
    > class · line 68
  - ChannelMember
    > class · line 97
  - ChannelMemberModel
    > class · line 133
  - ChannelFile
    > class · line 164
  - ChannelFileModel
    > class · line 180
  - ChannelWebhook
    > class · line 193
  - ChannelWebhookModel
    > class · line 210
  - ChannelResponse
    > class · line 230
  - ChannelForm
    > class · line 237
  - CreateChannelForm
    > class · line 247
  - ChannelWebhookForm
    > class · line 252
    - check_profile_image_url()
  - … (+1 more)
- comments.py
  open-webui-main/backend/open_webui/models/comments.py · 170 lines
  > Resource discussions. All operations use the caller's transaction.
  - Comment
    > class · line 15
  - CommentReaction
    > class · line 37
  - CommentAnchor
    > class · line 47
  - CommentPosition
    > A spot on a canvas: canvas coordinates, or shares of the width and height of the node it targets.
  - CommentContentForm
    > class · line 67
    - nonempty()
  - CommentForm
    > class · line 79
  - CommentReplyForm
    > class · line 89
  - CommentUpdateForm
    > class · line 94
  - comment_responses()
    > function · line 98
  - delete_resource_comments()
    > Lock resources before cleanup so concurrent comment creation cannot leave orphans.
  - cleanup_comments_for_deleted_user()
    > Remove reactions and clear authorship, preserving comment text and threads.
- auths.py
  open-webui-main/backend/open_webui/models/auths.py · 462 lines
  > Auth credential models and data-access layer.
  - Auth
    > Maps a user ID to an email/password pair.
  - MfaLimit
    > class · line 39
  - MfaResetTicket
    > class · line 44
  - MfaChallenge
    > class · line 49
  - MfaData
    > class · line 62
  - AuthModel
    > Pydantic mirror of the ``auth`` table row.
  - Token
    > JWT bearer-token response wrapper.
  - ApiKey
    > class · line 95
  - SigninResponse
    > class · line 99
  - SessionUserResponse
    > class · line 103
  - BearerSessionUserResponse
    > class · line 108
  - SessionUserInfoResponse
    > class · line 112
  - … (+19 more)
- notes.py
  open-webui-main/backend/open_webui/models/notes.py · 1325 lines
  - NotePageConflict
    > class · line 40
  - NotePageOperation
    > class · line 58
  - Note
    > class · line 502
  - NoteModel
    > class · line 545
    - sanitize_data()
  - NoteLink
    > One link or embed in a page, derived from its content on every write.
  - NoteHistory
    > A page's content as it was, kept when an editing session ends and before it is replaced.
  - NoteForm
    > class · line 625
    - sanitize_data()
  - NoteUpdateForm
    > class · line 640
    - sanitize_data()
  - NoteUserResponse
    > class · line 655
  - NoteItemResponse
    > class · line 661
  - NoteListResponse
    > class · line 671
  - NoteTable
    > class · line 676
    - insert_new_note()
    - get_notes()
    - search_notes()
    - get_notes_by_user_id()
    - get_note_by_id()
    - get_note_ids_by_file_id()
      > Find current file attachments in notes owned by the file owner.
    - update_note_by_id()
    - toggle_note_pinned_by_id()
    - … (+18 more)
  - … (+18 more)
- tools.py
  open-webui-main/backend/open_webui/models/tools.py · 481 lines
  > Tool models, forms, and database operations.
  - Tool
    > class · line 28
  - ToolMeta
    > class · line 45
    - check_profile_image_url()
  - ToolModel
    > class · line 65
  - ToolUserModel
    > class · line 87
  - ToolResponse
    > class · line 91
  - ToolUserResponse
    > class · line 103
  - ToolAccessResponse
    > class · line 109
  - ToolForm
    > class · line 113
  - ToolValves
    > class · line 122
  - ToolsTable
    > class · line 126
    - insert_new_tool()
    - get_tool_by_id()
      > Fetch a single tool by primary key, including access grants.
    - get_tools_by_ids()
      > Batch-fetch multiple tools by ID, returning a dict keyed by tool ID.
    - get_tool_owner_ids_by_file_id()
    - is_tool_active()
    - toggle_tool_by_id()
    - get_tools()
    - get_tools_by_user_id()
    - … (+11 more)
- tags.py
  open-webui-main/backend/open_webui/models/tags.py · 307 lines
  > Tag models and database operations.
  - Tag
    > class · line 34
  - ResourceTag
    > class · line 50
  - TagModel
    > class · line 66
  - TagChatIdForm
    > class · line 78
  - TagTable
    > class · line 119
    - insert_new_tag()
      > Create a new tag, deriving the id from the name.
    - get_tags_by_user_id()
    - update_tag_color_by_name_and_user_id()
    - ensure_tags_exist()
      > Create tag rows for any *names* that don't already exist for *user_id*.
    - get_tags_by_resource()
    - get_tags_by_resources()
      > Each resource's tags as list rows show them: id, name and color.
    - get_tag_counts()
      > Tags on the resources in the *resource_ids* select, with how many carry each.
    - add_tags_to_resources()
      > Add tags to the user's resources in one transaction, as {resource id: tag ids}.
    - … (+3 more)
  - get_tag_id()
    > function · line 83
  - resource_tag_filter()
    > Condition for resources with any of *tag_ids*; 'none' means untagged.
  - delete_resource_tags()
    > Remove these resources' links, and the tags nothing else uses. The caller commits.
  - delete_unused_tags()
    > Delete the user's *tag_ids* that no resource carries any more. The caller commits.
- messages.py
  open-webui-main/backend/open_webui/models/messages.py · 850 lines
  - MessageReaction
    > class · line 33
  - MessageReactionModel
    > class · line 42
  - Message
    > class · line 52
  - MessageModel
    > class · line 78
    - etag()
  - MessageForm
    > class · line 110
  - Reactions
    > class · line 119
  - MessageUserResponse
    > class · line 125
  - MessageUserSlimResponse
    > class · line 129
    - summarize_data()
  - MessageReplyToResponse
    > class · line 147
  - MessageWithReactionsResponse
    > class · line 151
    - summarize_data()
  - MessageResponse
    > class · line 161
  - MessageTable
    > class · line 167
    - insert_new_message()
    - insert_new_app_message()
    - update_app_message_by_id()
    - get_message_by_id()
    - get_thread_replies_by_message_id()
    - get_reply_user_ids_by_message_id()
    - get_messages_by_channel_id()
    - get_messages_by_parent_id()
    - … (+17 more)
- tasks.py
  open-webui-main/backend/open_webui/models/tasks.py · 658 lines
  - Task
    > class · line 98
  - TaskHistory
    > class · line 133
  - TaskModel
    > class · line 151
  - TaskHistoryModel
    > class · line 179
  - TaskForm
    > class · line 193
    - check_tags()
    - strip_title()
    - check_due_date()
  - TaskUpdateForm
    > Every field is optional: a missing field stays as it is, and null clears it.
    - strip_title()
    - check_due_date()
  - TasksTable
    > class · line 347
    - next_number()
      > Take the folder's next task number; the caller's transaction keeps it.
    - insert_new_task()
    - get_task_by_id()
    - get_task_by_number()
    - get_tasks()
      > A page of the tasks in folders the caller may read (`readable_folder_ids`, a select of ids).
    - update_task()
      > Apply checked changes and record what changed; `changes` holds only the fields to set.
    - move_task()
      > Move a task to another folder, with that folder's next number and its matching status.
    - remap_statuses()
      > After a folder's statuses change, move tasks off removed statuses and refresh their times.
    - … (+7 more)
  - task_statuses()
    > The folder's statuses in order, or the default workflow when it has none.
  - status_glyph()
    > function · line 75
  - default_status()
    > Where new tasks start: the first status to do, else the first status.
  - matching_status()
    > The first status with this glyph, for a task whose status is gone or that changes folder.
  - parse_due_date()
    > function · line 89
  - … (+4 more)
- functions.py
  open-webui-main/backend/open_webui/models/functions.py · 503 lines
  > Function (filter/action/pipe) models, forms, and database operations.
  - Function
    > class · line 22
  - FunctionMeta
    > class · line 41
  - FunctionModel
    > class · line 47
  - FunctionWithValvesModel
    > class · line 64
  - FunctionResponse
    > class · line 84
  - FunctionUserResponse
    > class · line 99
  - FunctionForm
    > class · line 103
  - FunctionValves
    > class · line 111
  - FunctionsTable
    > class · line 115
    - insert_new_function()
    - sync_functions()
    - get_function_by_id()
    - get_functions_by_ids()
      > Batch fetch multiple functions by their IDs in a single query.
    - get_functions()
    - get_function_list()
    - get_functions_by_type()
    - get_global_filter_functions()
    - … (+14 more)
- auth_sessions.py
  open-webui-main/backend/open_webui/models/auth_sessions.py · 127 lines
  > Renewable human sessions. Pending browser logins become the same session row.
  - AuthSession
    > class · line 11
  - AuthSessionModel
    > class · line 28
  - AuthSessionsTable
    > class · line 48
    - get()
    - create()
    - change()
    - record_activity()
    - revoke()
    - list()
  - session_deadline()
    > function · line 40
- teams.py
  open-webui-main/backend/open_webui/models/teams.py · 767 lines
  - Team
    > class · line 32
  - TeamModel
    > class · line 65
  - TeamMember
    > class · line 90
  - TeamMemberModel
    > class · line 109
  - TeamPermissions
    > What owners may open to all members, each set to the lowest team role allowed, as Linear's team
  - TeamForm
    > class · line 154
    - validate_name()
    - validate_identifier()
    - validate_data()
    - validate_meta()
  - TeamResponse
    > class · line 205
  - TeamInfoResponse
    > class · line 211
  - TeamMemberUserResponse
    > class · line 217
  - TeamMemberListResponse
    > class · line 225
  - TeamMembershipError
    > class · line 230
  - TeamsTable
    > class · line 352
    - insert_new_team()
      > Create a team owned by its creator. Under a parent, the creator also joins every ancestor.
    - get_team_by_id()
    - is_team_owner()
      > Owners of a team are its own owners and the owners of every team above it.
    - get_team_response()
    - get_teams_by_member_id()
      > The user's teams: active ones, or only archived ones with archived=True.
    - get_sub_teams()
    - can_see_team()
    - get_all_teams()
      > Every team, archived ones too, for the admin Teams page.
    - … (+12 more)
  - … (+10 more)
- automations.py
  open-webui-main/backend/open_webui/models/automations.py · 754 lines
  - Automation
    > class · line 22
  - AutomationRun
    > class · line 46
  - AutomationMachineConfig
    > class · line 66
  - AutomationTarget
    > class · line 71
  - AutomationSchedule
    > class · line 101
  - AutomationWebhook
    > class · line 106
  - AutomationPromptAction
    > class · line 115
  - AutomationTool
    > A tool a code action calls, resolved in the chat that created it.
  - AutomationCodeAction
    > Python run without a model on every trigger; a prompt it sends goes to `target` with `model_id`.
  - AutomationData
    > class · line 146
  - AutomationCodeResult
    > What a code action returns. Returning nothing keeps the state and runs no prompt.
  - AutomationModel
    > class · line 180
  - … (+11 more)
- canvases.py
  open-webui-main/backend/open_webui/models/canvases.py · 339 lines
  - Canvas
    > class · line 87
  - CanvasModel
    > class · line 107
  - CanvasForm
    > class · line 124
  - CanvasUpdateForm
    > class · line 131
  - CanvasUserResponse
    > class · line 136
  - CanvasListResponse
    > class · line 140
  - CanvasTable
    > class · line 145
    - insert_new_canvas()
    - get_canvas_by_id()
    - search_canvases()
    - get_owners()
      > Who owns the canvases the list shows, for its owner filter.
    - update_canvas_by_id()
    - get_canvases_by_folder_id_and_user_id()
    - update_canvas_folder_id_by_id()
    - move_canvases_by_folder_id()
    - … (+3 more)
  - normalize_canvas_data()
    > The canvas maps, with the text search reads: node text and labels, edge labels.
  - strokes_of()
    > A drawing's strokes; a line, and a drawing from before drawings held several, has its one in points.
  - canvas_preview()
    > What a list tile draws: boxes by position, size and color, arrows from center to center, strokes as lines.
- skills.py
  open-webui-main/backend/open_webui/models/skills.py · 555 lines
  - Skill
    > class · line 25
  - SkillMeta
    > class · line 42
  - SkillModel
    > class · line 47
  - SkillUserModel
    > class · line 69
  - SkillResponse
    > class · line 73
  - SkillUserResponse
    > class · line 88
  - SkillAccessResponse
    > class · line 94
  - SkillDetailResponse
    > class · line 98
  - SkillData
    > class · line 102
  - SkillForm
    > class · line 107
  - SkillListResponse
    > class · line 122
  - SkillAccessListResponse
    > class · line 127
  - … (+3 more)
- artifacts.py
  open-webui-main/backend/open_webui/models/artifacts.py · 386 lines
  - Artifact
    > class · line 14
  - ArtifactModel
    > class · line 36
  - ArtifactResponse
    > An artifact as the app shows it: which files it has, never where they are stored.
    - hide_storage_path()
  - ArtifactListResponse
    > class · line 82
  - ArtifactTable
    > class · line 100
    - insert_new_artifact()
    - get_artifact_by_id()
    - search_artifacts()
    - get_owners()
      > Who owns the artifacts the list shows, for its owner filter.
    - update_artifact_by_id()
      > Change the page or its title, as a new version.
    - update_artifact_version()
      > Make an earlier version the live one. What the page saved stays.
    - update_artifact_state_by_id()
      > Save values by key; null removes a key. Not an edit, so no new version.
    - update_artifact_preview_by_id()
      > Set the picture of the live version, if it still is that. Returns whether it did, and the picture before it.
    - … (+7 more)
  - artifact_snapshot()
    > function · line 87
  - get_artifact_snapshot()
    > function · line 91
- calendar.py
  open-webui-main/backend/open_webui/models/calendar.py · 991 lines
  - Calendar
    > class · line 37
  - CalendarEvent
    > class · line 54
  - CalendarEventAttendee
    > class · line 84
  - CalendarModel
    > class · line 105
  - CalendarEventModel
    > class · line 124
  - CalendarEventAttendeeModel
    > class · line 148
  - CalendarForm
    > class · line 164
  - CalendarUpdateForm
    > class · line 172
  - CalendarEventForm
    > class · line 211
  - CalendarEventUpdateForm
    > class · line 226
  - RSVPForm
    > class · line 242
  - CalendarAccessResponse
    > class · line 249
  - … (+7 more)
- oauth_sessions.py
  open-webui-main/backend/open_webui/models/oauth_sessions.py · 341 lines
  - OAuthSession
    > class · line 21
  - OAuthSessionModel
    > class · line 40
  - OAuthSessionResponse
    > class · line 55
  - OAuthSessionTable
    > class · line 62
    - create_session()
      > Create a new OAuth session
    - get_session_by_id()
      > Get OAuth session by ID
    - get_session_by_id_and_user_id()
      > Get OAuth session by ID and user ID
    - get_session_by_provider_and_user_id()
      > Get OAuth session by provider and user ID
    - get_sessions_by_user_id()
      > Get all OAuth sessions for a user
    - update_session_by_id()
      > Update OAuth session tokens
    - delete_session_by_id()
      > Delete an OAuth session
    - delete_sessions_by_user_id()
      > Delete all OAuth sessions for a user
    - … (+4 more)
- shared_chats.py
  open-webui-main/backend/open_webui/models/shared_chats.py · 244 lines
  - ShareChatForm
    > class · line 17
  - SharedChat
    > class · line 24
  - SharedChatModel
    > class · line 38
  - SharedChatResponse
    > class · line 52
  - SharedChatsTable
    > class · line 64
    - create()
      > Create a snapshot of the chat for link sharing.
    - update()
      > Re-snapshot: update the shared chat with the current state of the original chat.
    - set_share_mode()
    - get_by_id()
      > Get a shared chat by its share token.
    - get_by_chat_id()
      > Get the shared chat for a given original chat. Returns the most recent one.
    - get_by_user_id()
      > List all shared chats created by a user.
    - delete_by_id()
      > Delete a shared chat by its share token.
    - delete_by_chat_id()
      > Delete all shared chats for a given original chat.
    - … (+1 more)
- pins.py
  open-webui-main/backend/open_webui/models/pins.py · 120 lines
  - ResourcePin
    > class · line 13
  - PinModel
    > class · line 28
  - PinTable
    > class · line 43
    - insert_pin()
      > Returns whether it was pinned now, and not already.
    - delete_pin()
      > Returns whether there was a pin to remove.
    - get_pins()
      > The user's pins on what they can still read, oldest first.
  - delete_resource_pins()
    > Remove everyone's pins on these resources. The caller commits.
- … and 14 more files

## Vector
20 files · 359 symbols · open-webui-main/backend/open_webui/retrieval/vector/
[Related: Open Webui Main / Backend / Open Webui]
[Related: Open Webui / Utils]
[Related: Routers]
- main.py
  open-webui-main/backend/open_webui/retrieval/vector/main.py · 106 lines
  - VectorItem
    > class · line 7
  - GetResult
    > class · line 14
  - SearchResult
    > class · line 20
  - VectorDBBase
    > Abstract base class for all vector database backends.
    - has_collection()
      > Check if the collection exists in the vector DB.
    - delete_collection()
      > Delete a collection from the vector DB.
    - insert()
      > Insert a list of vector items into a collection.
    - upsert()
      > Insert or update vector items in a collection.
    - search()
      > Search for similar vectors in a collection.
    - hybrid_search()
      > Search using a backend-native hybrid keyword/vector implementation when available.
    - query()
      > Query vectors from a collection using metadata filter.
    - get()
      > Retrieve all vectors from a collection.
    - … (+3 more)
- utils.py
  open-webui-main/backend/open_webui/retrieval/vector/utils.py · 149 lines
  - filter_metadata()
    > function · line 22
  - process_metadata()
    > function · line 38
  - iter_filter_conditions()
    > function · line 64
  - normalize_filter()
    > function · line 74
  - metadata_matches_filter()
    > function · line 78
  - merge_hybrid_search_results()
    > function · line 91
- async_client.py
  open-webui-main/backend/open_webui/retrieval/vector/async_client.py · 149 lines
  > Async facade over the synchronous VECTOR_DB_CLIENT.
  - AsyncVectorDBClient
    > Awaitable mirror of `VectorDBBase` that off-loads each call to a thread.
    - sync()
      > Escape hatch for code that must call the sync client directly
    - supports_hybrid_search()
    - has_collection()
    - delete_collection()
    - insert()
    - upsert()
    - search()
    - hybrid_search()
    - … (+5 more)
- factory.py
  open-webui-main/backend/open_webui/retrieval/vector/factory.py · 124 lines
  - Vector
    > class · line 14
    - get_vector()
      > get vector db instance by vector type
  - get_vector_db_client()
    > Initialize slim's remote client on first use so chat can start without it.
- dbs/pgvector.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/pgvector.py · 812 lines
  - DocumentChunk
    > class · line 73
  - PgvectorClient
    > class · line 88
    - check_vector_length()
      > Check if the VECTOR_LENGTH matches the existing vector column dimension in the database.
    - adjust_vector_length()
    - insert()
    - upsert()
    - search()
    - hybrid_search()
    - query()
    - get()
    - … (+12 more)
  - pgcrypto_encrypt()
    > function · line 65
  - pgcrypto_decrypt()
    > function · line 69
- dbs/milvus.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/milvus.py · 699 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - MilvusClient
    > class · line 244
    - has_collection()
    - list_collections()
    - delete_collection()
    - search()
    - hybrid_search()
    - query()
    - get()
    - insert()
    - … (+7 more)
  - _escape_milvus_string()
    > function · line 53
  - _milvus_literal()
    > function · line 59
  - _metadata_exprs()
    > function · line 69
  - _chunk_text()
    > function · line 82
  - _truncate_text()
    > function · line 86
  - _write_in_batches()
    > function · line 90
  - _bm25_rows()
    > function · line 95
  - _add_bm25_fields()
    > function · line 107
  - _supports_bm25()
    > function · line 119
  - _has_bm25_field()
    > function · line 123
  - _pending_bm25_collections()
    > Finishes or clears an interrupted run, then maps each collection left to migrate to its dimension.
  - … (+3 more)
- dbs/oracle23ai.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/oracle23ai.py · 868 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - Oracle23aiClient
    > Oracle Vector Database Client for vector similarity search using Oracle Database 23ai.
    - get_connection()
      > Acquire a connection from the connection pool with retry logic.
    - check_vector_length()
      > Check vector length compatibility (placeholder).
    - adjust_vector_length()
      > Adjust vector to the expected length if needed.
    - insert()
      > Insert vector items into the database.
    - upsert()
      > Update or insert vector items into the database.
    - search()
      > Search for similar vectors in the database.
    - query()
      > Query items based on metadata filters.
    - get()
      > Get all items in a collection.
    - … (+14 more)
  - _metadata_where()
    > function · line 66
- dbs/valkey.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/valkey.py · 776 lines
  - ValkeyClient
    > class · line 151
    - close()
      > Close both GLIDE clients, flushing in-flight requests.
    - has_collection()
    - list_collections()
    - delete_collection()
    - insert()
    - upsert()
    - search()
    - query()
    - … (+17 more)
  - _import_glide()
    > Lazily import glide_sync so the module can be loaded without valkey-glide-sync installed.
  - _vector_to_bytes()
    > Pack a list of floats as a float32 little-endian binary blob.
  - _escape_tag_value()
    > Escape special characters for RediSearch/Valkey-Search TAG field queries.
  - _build_filter_expression()
    > Translate a Chroma-style filter dict into a valkey-search filter expression.
  - _decode()
    > Decode bytes to str; pass through str unchanged.
- dbs/s3vector.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/s3vector.py · 744 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - S3VectorClient
    > AWS S3 Vector integration for Open WebUI Knowledge.
    - has_collection()
      > Check if a vector index exists using direct lookup.
    - list_collections()
    - delete_collection()
      > Delete an entire S3 Vector index/collection.
    - insert()
      > Insert vector items into the S3 Vector index. Create index if it does not exist.
    - upsert()
      > Insert or update vector items in the S3 Vector index. Create index if it does not exist.
    - search()
      > Search for similar vectors in a collection using multiple query vectors.
    - query()
      > Query vectors from a collection using metadata filter.
    - get()
      > Retrieve all vectors from a collection.
    - … (+5 more)
- dbs/mariadb_vector.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/mariadb_vector.py · 589 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - MariaDBVectorClient
    > MariaDB + MariaDB Vector backend using DBAPI cursor parameter binding.
    - adjust_vector_length()
      > Pad or truncate a vector to match `self.vector_length`.
    - insert()
      > Insert items into the given collection (best-effort, ignores duplicates).
    - upsert()
      > Insert or update items in the given collection by primary key.
    - search()
      > Perform a vector similarity search.
    - query()
      > Retrieve documents by metadata filter (non-vector query).
    - get()
      > Retrieve documents in a collection without filtering (optionally limited).
    - delete()
      > Delete rows from a collection by id list and/or metadata filter.
    - reset()
      > Truncate the vector table (drops all collections).
    - … (+10 more)
  - _embedding_to_f32_bytes()
    > Convert a Python float vector into the binary payload expected by MariaDB VECTOR.
  - _safe_json()
    > Normalize a potentially JSON-like value into a Python dict.
- dbs/pinecone.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/pinecone.py · 529 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - PineconeClient
    > class · line 46
    - has_collection()
      > Check if a collection exists by searching for at least one item.
    - delete_collection()
      > Delete a collection by removing all vectors with the collection name in metadata.
    - insert()
      > Insert vectors into a collection.
    - upsert()
      > Upsert (insert or update) vectors into a collection.
    - insert_async()
      > Async version of insert using asyncio and run_in_executor for improved performance.
    - upsert_async()
      > Async version of upsert using asyncio and run_in_executor for improved performance.
    - search()
      > Search for similar vectors in a collection.
    - query()
      > Query vectors by metadata filter.
    - … (+11 more)
- dbs/milvus_multitenancy.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/milvus_multitenancy.py · 424 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - MilvusClient
    > class · line 76
    - has_collection()
    - upsert()
    - search()
    - hybrid_search()
    - delete()
    - reset()
    - delete_collection()
    - query()
    - … (+6 more)
  - _validate_resource_id()
    > function · line 58
  - _validate_metadata_key()
    > function · line 64
  - _escape_milvus_string()
    > function · line 70
- dbs/opengauss.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/opengauss.py · 407 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - OpenGaussDialect
    > class · line 36
    - _get_server_version_info()
  - DocumentChunk
    > class · line 79
  - OpenGaussClient
    > class · line 95
    - check_vector_length()
    - adjust_vector_length()
    - insert()
    - upsert()
    - search()
    - query()
    - get()
    - delete()
    - … (+5 more)
  - _metadata_clause()
    > function · line 89
- dbs/qdrant_multitenancy.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/qdrant_multitenancy.py · 400 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - QdrantClient
    > class · line 48
    - has_collection()
      > Check if a logical collection exists by checking for any points with the tenant ID.
    - delete()
      > Delete vectors by ID or filter from a collection with tenant isolation.
    - search()
      > Search for the nearest neighbor items based on the vectors with tenant isolation.
    - query()
      > Query points with filters and tenant isolation.
    - list_collections()
      > Logical collection names: the tenant IDs in each shared collection.
    - get()
      > Get all items in a collection with tenant isolation.
    - upsert()
      > Upsert items with tenant ID.
    - insert()
      > Insert items with tenant ID.
    - … (+9 more)
  - _tenant_filter()
    > function · line 39
  - _metadata_filter()
    > function · line 43
- dbs/weaviate.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/weaviate.py · 347 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - WeaviateClient
    > class · line 71
    - has_collection()
    - list_collections()
    - delete_collection()
    - insert()
    - upsert()
    - search()
    - query()
    - get()
    - … (+4 more)
  - _convert_uuids_to_strings()
    > Recursively convert UUID objects to strings in nested data structures.
  - _metadata_filter()
    > function · line 57
- dbs/elasticsearch.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/elasticsearch.py · 320 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - ElasticsearchClient
    > Important:
    - has_collection()
    - list_collections()
    - delete_collection()
    - search()
    - query()
    - get_or_create_index()
    - get()
    - insert()
    - … (+10 more)
  - _metadata_filter()
    > function · line 29
- dbs/qdrant.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/qdrant.py · 278 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - QdrantClient
    > class · line 41
    - has_collection()
    - list_collections()
    - delete_collection()
    - search()
    - query()
    - get()
    - insert()
    - upsert()
    - … (+8 more)
  - _metadata_filter()
    > function · line 36
- dbs/opensearch.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/opensearch.py · 270 lines
  > NOTE: This vector database integration is community-supported and maintained on a best-effort basis.
  - OpenSearchClient
    > class · line 31
    - has_collection()
    - list_collections()
    - delete_collection()
    - search()
    - query()
    - get()
    - insert()
    - upsert()
    - … (+8 more)
  - _metadata_filter()
    > function · line 25
- dbs/chroma.py
  open-webui-main/backend/open_webui/retrieval/vector/dbs/chroma.py · 213 lines
  - ChromaClient
    > class · line 34
    - has_collection()
    - delete_collection()
    - search()
    - query()
    - get()
    - list_collections()
    - insert()
    - upsert()
    - … (+2 more)
- type.py
  open-webui-main/backend/open_webui/retrieval/vector/type.py · 18 lines
  - VectorType
    > class · line 4

## Web
34 files · 114 symbols · open-webui-main/backend/open_webui/retrieval/web/
[Related: Open Webui / Utils]
[Related: Routers]
[Related: Open Webui Main / Backend / Open Webui]
- main.py
  open-webui-main/backend/open_webui/retrieval/web/main.py · 51 lines
  - SearchResult
    > class · line 47
  - get_filtered_results()
    > function · line 11
- utils.py
  open-webui-main/backend/open_webui/retrieval/web/utils.py · 1281 lines
  - _SafeHTTPConn
    > class · line 224
  - _SafeHTTPSConn
    > class · line 228
  - _SafeHTTPPool
    > class · line 232
  - _SafeHTTPSPool
    > class · line 236
  - _SSRFSafeAdapter
    > requests adapter that rejects filter-listed request targets and non-global IPs at connect time.
    - init_poolmanager()
    - send()
  - _SSRFSafeConnector
    > Rejects filter-listed request targets, and non-global IPs on each new connection.
    - connect()
    - _resolve_host()
  - RateLimitMixin
    > class · line 377
    - _wait_for_rate_limit()
      > Wait to respect the rate limit if specified.
    - _sync_wait_for_rate_limit()
      > Synchronous version of rate limit wait.
  - SafeExaLoader
    > class · line 397
    - lazy_load()
    - alazy_load()
  - URLProcessingMixin
    > class · line 502
    - _verify_ssl_cert()
      > Verify SSL certificate for a URL.
    - _safe_process_url()
      > Perform safety checks before processing a URL.
    - _safe_process_url_sync()
      > Synchronous version of safety checks.
  - SafeFireCrawlLoader
    > class · line 522
    - lazy_load()
    - alazy_load()
  - SafeTavilyLoader
    > class · line 600
    - lazy_load()
      > Load documents with rate limiting support, delegating to TavilyLoader.
    - alazy_load()
      > Async version with rate limiting and SSL verification.
  - SafeMicrosoftWebIQLoader
    > class · line 712
    - lazy_load()
    - alazy_load()
  - … (+18 more)
- azure.py
  open-webui-main/backend/open_webui/retrieval/web/azure.py · 125 lines
  - search_azure()
    > Search using Azure AI Search.
- firecrawl.py
  open-webui-main/backend/open_webui/retrieval/web/firecrawl.py · 233 lines
  - build_firecrawl_url()
    > function · line 20
  - build_firecrawl_headers()
    > function · line 30
  - get_firecrawl_timeout_seconds()
    > function · line 37
  - get_firecrawl_scrape_timeout_ms()
    > function · line 49
  - get_firecrawl_client_timeout_seconds()
    > function · line 58
  - get_firecrawl_retry_delay()
    > function · line 63
  - request_firecrawl_json()
    > function · line 74
  - get_firecrawl_result_url()
    > function · line 125
  - scrape_firecrawl_url()
    > function · line 137
  - search_firecrawl()
    > function · line 180
- exa.py
  open-webui-main/backend/open_webui/retrieval/web/exa.py · 57 lines
  - search_exa()
    > Search using Exa Search API and return the results as a list of SearchResult objects.
- yandex.py
  open-webui-main/backend/open_webui/retrieval/web/yandex.py · 153 lines
  - xml_element_contents_to_string()
    > function · line 19
  - search_yandex()
    > function · line 32
- perplexity.py
  open-webui-main/backend/open_webui/retrieval/web/perplexity.py · 102 lines
  - search_perplexity()
    > Search using Perplexity API and return the results as a list of SearchResult objects.
- searxng.py
  open-webui-main/backend/open_webui/retrieval/web/searxng.py · 91 lines
  - search_searxng()
    > Query a SearXNG instance and return results sorted by relevance score.
  - _get_ssl_context()
    > function · line 27
- yacy.py
  open-webui-main/backend/open_webui/retrieval/web/yacy.py · 89 lines
  - search_yacy()
    > Search a Yacy instance for a given query and return the results as a list of SearchResult objects.
- bing.py
  open-webui-main/backend/open_webui/retrieval/web/bing.py · 76 lines
  - search_bing()
    > function · line 16
  - main()
    > function · line 48
- linkup.py
  open-webui-main/backend/open_webui/retrieval/web/linkup.py · 75 lines
  - search_linkup()
    > Search using the Linkup Search API.
- ydc.py
  open-webui-main/backend/open_webui/retrieval/web/ydc.py · 74 lines
  - search_youcom()
    > Search using You.com's YDC Index API and return the results as a list of SearchResult objects.
  - _build_snippet()
    > Combine the description and snippets list into a single string.
- perplexity_search.py
  open-webui-main/backend/open_webui/retrieval/web/perplexity_search.py · 70 lines
  - search_perplexity_search()
    > Search using Perplexity API and return the results as a list of SearchResult objects.
- brave_llm_context.py
  open-webui-main/backend/open_webui/retrieval/web/brave_llm_context.py · 67 lines
  - search_brave_llm_context()
    > Search using Brave's LLM Context API and return pre-extracted, relevance-scored
- google_pse.py
  open-webui-main/backend/open_webui/retrieval/web/google_pse.py · 67 lines
  - search_google_pse()
    > Query Google Programmable Search Engine with automatic pagination.
- serply.py
  open-webui-main/backend/open_webui/retrieval/web/serply.py · 67 lines
  - search_serply()
    > Search using serper.dev's API and return the results as a list of SearchResult objects.
- external.py
  open-webui-main/backend/open_webui/retrieval/web/external.py · 61 lines
  - search_external()
    > function · line 13
- staan.py
  open-webui-main/backend/open_webui/retrieval/web/staan.py · 61 lines
  - search_staan()
    > Search using Staan's Web Search API and return the results as a list of SearchResult objects.
  - _build_snippet()
    > Combine the snippet and the extra snippets list into a single string.
- microsoft_web_iq.py
  open-webui-main/backend/open_webui/retrieval/web/microsoft_web_iq.py · 59 lines
  - search_microsoft_web_iq()
    > function · line 13
- bocha.py
  open-webui-main/backend/open_webui/retrieval/web/bocha.py · 57 lines
  - search_bocha()
    > Search using Bocha's Search API and return the results as a list of SearchResult objects.
  - _parse_response()
    > function · line 11
- brave.py
  open-webui-main/backend/open_webui/retrieval/web/brave.py · 57 lines
  - search_brave()
    > Query the Brave Web Search API and return normalised results.
- duckduckgo.py
  open-webui-main/backend/open_webui/retrieval/web/duckduckgo.py · 57 lines
  - search_duckduckgo()
    > Search using DuckDuckGo's Search API and return the results as a list of SearchResult objects.
- searchapi.py
  open-webui-main/backend/open_webui/retrieval/web/searchapi.py · 54 lines
  - search_searchapi()
    > Search using searchapi.io's API and return the results as a list of SearchResult objects.
- tavily.py
  open-webui-main/backend/open_webui/retrieval/web/tavily.py · 54 lines
  - search_tavily()
    > Search using Tavily's Search API and return the results as a list of SearchResult objects.
- ollama.py
  open-webui-main/backend/open_webui/retrieval/web/ollama.py · 53 lines
  - search_ollama_cloud()
    > Search using Ollama Search API and return the results as a list of SearchResult objects.
- sougou.py
  open-webui-main/backend/open_webui/retrieval/web/sougou.py · 52 lines
  - search_sougou()
    > function · line 10
- jina_search.py
  open-webui-main/backend/open_webui/retrieval/web/jina_search.py · 51 lines
  - search_jina()
    > Search using Jina's Search API and return the results as a list of SearchResult objects.
- serpapi.py
  open-webui-main/backend/open_webui/retrieval/web/serpapi.py · 47 lines
  - search_serpapi()
    > Search using serpapi.com's API and return the results as a list of SearchResult objects.
- openserp.py
  open-webui-main/backend/open_webui/retrieval/web/openserp.py · 46 lines
  - search_openserp()
    > Query an OpenSERP instance and return normalised results.
- serphouse.py
  open-webui-main/backend/open_webui/retrieval/web/serphouse.py · 45 lines
  - search_serphouse()
    > Query SERPHouse and return normalised organic results.
- … and 4 more files

## Routers
47 files · 1420 symbols · open-webui-main/backend/open_webui/routers/
[Related: Models]
[Related: Open Webui / Utils]
[Related: Open Webui Main / Backend / Open Webui]
- mcp.py #focal
  open-webui-main/backend/open_webui/routers/mcp.py · 298 lines
  > Open WebUI's tools as MCP servers, over Streamable HTTP.
  - GET /
  - GET /{server_id}
  - POST /
  - POST /{server_id}
  - tool_name()
    > function · line 58
  - unavailable()
    > function · line 63
  - connect()
    > function · line 71
  - read_message()
    > The JSON-RPC request to answer, or the response to send instead.
  - reply()
    > function · line 92
  - error()
    > function · line 96
  - initialize()
    > function · line 100
  - build_tools()
    > The tools a chat would get, as a chat's tool dict, and the MCP clients to disconnect afterwards.
  - open_stream()
    > function · line 193
  - handle_tools()
    > function · line 199
  - handle_server()
    > function · line 269
- images.py
  open-webui-main/backend/open_webui/routers/images.py · 1329 lines
  - GET /config
  - POST /config/update
  - POST /connections/verify
  - GET /models
  - GET /connections/models
  - POST /generations
  - ImageConnection
    > class · line 245
  - ImagesConfig
    > class · line 256
  - CreateImageForm
    > class · line 434
  - EditImageForm
    > class · line 964
  - get_config_values()
    > function · line 103
  - get_image_config()
    > function · line 108
  - config_updates()
    > function · line 112
  - normalize_openai_edit_image_data_url()
    > function · line 116
  - get_masked_image()
    > The image as a PNG that is transparent over the area to edit.
  - get_unmasked_image()
    > A masked image without its alpha, with the masked area tinted red when *highlight* is set.
  - get_image_data_url()
    > Validate image bytes and encode them with their detected MIME type.
  - get_image_file_item()
    > function · line 198
  - … (+20 more)
- openai.py
  open-webui-main/backend/open_webui/routers/openai.py · 2147 lines
  - GET /config
  - POST /config/update
  - POST /audio/speech
  - GET /models
  - GET /models/{url_idx}
  - GET /models/{url_idx}/catalog
  - OpenAIConfigForm
    > class · line 511
  - ProviderModelOperationForm
    > class · line 913
  - ConnectionVerificationForm
    > class · line 1028
  - ResponsesForm
    > class · line 1890
  - send_get_request()
    > function · line 88
  - get_models_request()
    > function · line 122
  - openai_reasoning_model_handler()
    > Handle reasoning model specific parameters
  - get_model_management_root_url()
    > function · line 180
  - get_provider_model_loaded_state()
    > function · line 190
  - get_openai_config()
    > function · line 228
  - get_openai_runtime_config()
    > function · line 233
  - normalize_openai_api_keys()
    > function · line 243
  - … (+37 more)
- retrieval.py
  open-webui-main/backend/open_webui/routers/retrieval.py · 3412 lines
  - GET /embedding
  - POST /embedding/update
  - GET /config
  - POST /config/update
  - POST /process/file
  - POST /process/text
  - CollectionNameForm
    > class · line 441
  - ProcessUrlForm
    > class · line 445
  - ProcessUrlResponse
    > class · line 449
  - SearchForm
    > class · line 459
  - OpenAIConfigForm
    > class · line 491
  - OllamaConfigForm
    > class · line 496
  - AzureOpenAIConfigForm
    > class · line 501
  - EmbeddingModelUpdateForm
    > class · line 507
  - WebConfig
    > class · line 825
  - ConfigForm
    > class · line 907
  - ProcessFileForm
    > class · line 1662
  - ProcessTextForm
    > class · line 1967
  - … (+48 more)
- files.py
  open-webui-main/backend/open_webui/routers/files.py · 1221 lines
  - POST /
  - GET /
  - GET /search
  - GET /user/search
  - GET /count
  - GET /user/count
  - ContentForm
    > class · line 858
  - FileRenameForm
    > class · line 1119
  - get_max_file_size_bytes()
    > function · line 80
  - process_uploaded_file()
    > function · line 233
  - upload_file()
    > function · line 394
  - upload_file_handler()
    > function · line 437
  - list_files()
    > function · line 642
  - search_files()
    > function · line 662
  - search_user_files()
    > function · line 684
  - count_files()
    > function · line 699
  - count_user_files()
    > function · line 708
  - delete_all_files()
    > function · line 719
  - … (+17 more)
- ollama.py
  open-webui-main/backend/open_webui/routers/ollama.py · 1851 lines
  - HEAD /
  - GET /
  - POST /verify
  - GET /config
  - POST /config/update
  - GET /api/tags
  - ConnectionVerificationForm
    > class · line 232
  - OllamaConfigForm
    > Payload for updating the Ollama connection configuration.
  - ModelNameForm
    > Generic form carrying an optional model identifier.
  - PushModelForm
    > Payload for pushing a model to a registry.
  - CreateModelForm
    > Payload for creating a new model via Modelfile.
  - CopyModelForm
    > Payload for duplicating an existing model under a new name.
  - GenerateEmbedForm
    > Payload for the newer /api/embed endpoint (batch-capable).
  - GenerateEmbeddingsForm
    > Payload for the legacy /api/embeddings endpoint (single-prompt).
  - GenerateCompletionForm
    > Payload for the Ollama /api/generate endpoint.
  - ChatMessage
    > A single message in an Ollama chat conversation.
    - check_at_least_one_field()
  - GenerateChatCompletionForm
    > Payload for the Ollama /api/chat endpoint.
  - OpenAIChatMessageContent
    > Content block within an OpenAI-style chat message.
  - … (+50 more)
- knowledge.py
  open-webui-main/backend/open_webui/routers/knowledge.py · 2592 lines
  - GET /
  - GET /owners
  - GET /search
  - GET /search/files
  - POST /create
  - POST /reindex
  - KnowledgeAccessResponse
    > class · line 138
  - KnowledgeAccessListResponse
    > class · line 142
  - ExternalKnowledgeSourceForm
    > class · line 525
  - ExternalKnowledgeCreateForm
    > class · line 531
  - ExternalKnowledgeSourceCreateForm
    > class · line 539
  - ExternalKnowledgeSourceUpdateForm
    > class · line 549
  - ExternalKnowledgeSourceTestForm
    > class · line 553
  - ExternalKnowledgeRetrieveTestForm
    > class · line 561
  - ExternalKnowledgeConnectionForm
    > class · line 567
  - ExternalKnowledgeConnectionListResponse
    > class · line 577
  - ExternalKnowledgeStoreListForm
    > class · line 582
  - KnowledgeFilesResponse
    > class · line 1133
  - … (+71 more)
- folders.py
  open-webui-main/backend/open_webui/routers/folders.py · 1293 lines
  - GET /
  - GET /active
  - POST /
  - GET /{id}
  - POST /{id}/update
  - POST /{id}/update/parent
  - ActiveFolderResponse
    > class · line 209
  - FolderResponse
    > class · line 394
  - FolderParentIdForm
    > class · line 528
  - FolderIsExpandedForm
    > class · line 598
  - FolderAccessGrantsForm
    > class · line 640
  - FolderNoteResponse
    > class · line 950
  - FolderNoteListResponse
    > class · line 954
  - FolderLibraryItem
    > class · line 1006
  - FolderLibraryResponse
    > class · line 1021
  - FolderChatStatusForm
    > class · line 1108
  - FolderChatPriorityForm
    > class · line 1143
  - get_folder_unread_counts()
    > function · line 73
  - … (+24 more)
- memories.py
  open-webui-main/backend/open_webui/routers/memories.py · 705 lines
  - GET /
  - POST /add
  - POST /update
  - POST /query
  - POST /search
  - POST /paths
  - AddMemoryForm
    > class · line 78
  - MemoryUpdateModel
    > class · line 85
  - MemoryOperationModel
    > class · line 91
  - UpdateMemoriesForm
    > class · line 99
  - SearchMemoriesForm
    > class · line 104
  - ListMemoryPathsForm
    > class · line 112
  - ReadMemoryPathForm
    > class · line 118
  - QueryMemoryForm
    > class · line 378
  - check_memories_permission()
    > function · line 39
  - get_memories()
    > The user's account memories, or with folder_id, the folder's memories, whoever added them.
  - reindex_memory_vectors_for_user()
    > function · line 135
  - get_request_chat_memories()
    > The memories the chat making this request can see.
  - … (+16 more)
- pipelines.py
  open-webui-main/backend/open_webui/routers/pipelines.py · 566 lines
  - GET /list
  - POST /upload
  - POST /add
  - DELETE /delete
  - GET /
  - GET /{pipeline_id}/valves
  - AddPipelineForm
    > class · line 303
  - DeletePipelineForm
    > class · line 353
  - get_sorted_filters()
    > function · line 37
  - get_openai_connection()
    > function · line 53
  - process_pipeline_inlet_filter()
    > function · line 59
  - process_pipeline_outlet_filter()
    > function · line 125
  - get_pipelines_list()
    > function · line 197
  - upload_pipeline()
    > function · line 216
  - add_pipeline()
    > function · line 309
  - delete_pipeline()
    > function · line 359
  - get_pipelines()
    > function · line 404
  - get_pipeline_valves()
    > function · line 439
  - … (+2 more)
- mfa.py
  open-webui-main/backend/open_webui/routers/mfa.py · 193 lines
  > MFA endpoints; challenges never authorize ordinary application requests.
  - GET /status
  - POST /challenge
  - POST /enroll/start
  - POST /enroll/confirm
  - POST /verify
  - POST /replace
  - MfaRoute
    > class · line 37
    - get_route_handler()
  - clear_challenge_cookie()
    > function · line 67
  - finish_login()
    > function · line 71
  - get_mfa_status()
    > function · line 97
  - get_mfa_challenge()
    > function · line 108
  - start_mfa_enrollment()
    > function · line 130
  - confirm_mfa_enrollment()
    > function · line 137
  - verify_mfa_challenge()
    > function · line 150
  - start_mfa_replacement()
    > function · line 161
  - regenerate_mfa_recovery_codes()
    > function · line 173
  - redeem_mfa_reset_token()
    > function · line 189
- tools.py
  open-webui-main/backend/open_webui/routers/tools.py · 1296 lines
  - GET /
  - GET /id/{id}/specs
  - POST /id/{id}/mcp/app/rpc
  - GET /list
  - POST /id/{id}/toggle
  - POST /load/url
  - MCPAppRPCForm
    > class · line 323
    - validate_params()
  - LoadUrlForm
    > class · line 480
  - ToolAccessGrantsForm
    > class · line 814
  - ToolVersionForm
    > class · line 1275
  - get_tool_module()
    > Get the tool module by its ID.
  - get_tools()
    > function · line 106
  - get_tool_specs()
    > Discover tools for an accessible connection. Currently supports MCP.
  - mcp_app_rpc()
    > function · line 357
  - get_tool_list()
    > function · line 403
  - toggle_tool_by_id()
    > function · line 446
  - github_url_to_raw_url()
    > function · line 484
  - load_tool_from_url()
    > function · line 502
  - … (+22 more)
- machines.py
  open-webui-main/backend/open_webui/routers/machines.py · 1022 lines
  > Machines: Open Terminal servers that Open WebUI reaches and proxies.
  - POST /ssh/keypair
  - POST /ssh/probe
  - POST /ssh/authorize
  - POST /ssh
  - GET /local
  - POST /local
  - SSHTarget
    > class · line 81
  - Pinned
    > class · line 87
  - InstallKeyForm
    > class · line 91
  - CreateForm
    > class · line 100
  - LocalForm
    > class · line 111
  - UpgradeForm
    > class · line 119
  - InstallForm
    > class · line 125
  - ConfigureForm
    > class · line 130
  - AccessPrincipal
    > class · line 491
  - AccessCheckForm
    > class · line 496
  - create_keypair()
    > function · line 147
  - probe()
    > function · line 153
  - … (+33 more)
- notes.py
  open-webui-main/backend/open_webui/routers/notes.py · 952 lines
  - GET /
  - GET /pinned
  - GET /search
  - GET /tags
  - GET /owners
  - GET /graph
  - NoteItemResponse
    > class · line 87
  - NoteTagForm
    > class · line 297
  - NoteTagColorForm
    > class · line 301
  - NoteResponse
    > class · line 434
  - NoteAccessGrantsForm
    > class · line 780
  - NoteFolderIdForm
    > class · line 836
  - check_notes_access()
    > function · line 51
  - truncate_note_data()
    > function · line 67
  - get_notes()
    > function · line 98
  - get_pinned_notes()
    > function · line 139
  - search_notes()
    > function · line 173
  - get_note_tag_counts()
    > Tags on the notes the list shows, with note counts, for its tag filter.
  - … (+24 more)
- chats.py
  open-webui-main/backend/open_webui/routers/chats.py · 2715 lines
  - GET /
  - GET /list
  - POST /read
  - GET /stats/usage
  - GET /stats/export
  - GET /stats/export/{chat_id}
  - ChatConfigForm
    > class · line 278
    - normalize_decisions_url()
    - normalize_decisions_model()
    - normalize_review_prompt()
    - validate_tool_search()
  - ChatConfigResponse
    > class · line 344
  - CompactChatForm
    > class · line 350
  - ChatStatsExportList
    > class · line 567
  - TagForm
    > class · line 1427
  - TagFilterForm
    > class · line 1431
  - ChatChildResponse
    > class · line 1523
  - MessagesForm
    > class · line 1757
  - MessageForm
    > class · line 1794
  - EventForm
    > class · line 1913
  - CloneForm
    > class · line 2067
  - ForkForm
    > class · line 2071
  - … (+79 more)
- channels.py
  open-webui-main/backend/open_webui/routers/channels.py · 2443 lines
  - GET /
  - GET /list
  - GET /users/{user_id}
  - POST /create
  - GET /{id}
  - GET /{id}/members
  - ChannelListItemResponse
    > class · line 199
  - ChannelFullResponse
    > class · line 426
  - ChannelMemberResponse
    > class · line 534
  - ChannelMemberListResponse
    > class · line 548
  - UpdateActiveMemberForm
    > class · line 649
  - UpdateMutedMemberForm
    > class · line 653
  - UpdateMembersForm
    > class · line 715
  - RemoveMembersForm
    > class · line 767
  - ChannelAccessGrantsForm
    > class · line 846
  - MessageUserResponse
    > class · line 1003
    - serialize_data()
  - PinMessageForm
    > class · line 1712
  - ReactionForm
    > class · line 1931
  - … (+47 more)
- models.py
  open-webui-main/backend/open_webui/routers/models.py · 1483 lines
  - GET /list
  - GET /all
  - GET /base/tags
  - GET /base
  - GET /tags
  - GET /owners
  - ModelExportResponse
    > class · line 504
  - ModelsImportForm
    > class · line 574
  - SyncModelsForm
    > class · line 818
  - ModelIdForm
    > class · line 861
  - ModelVersionForm
    > class · line 1029
  - ModelAccessGrantsForm
    > class · line 1353
  - model_response()
    > function · line 78
  - add_chat_variables_schema()
    > function · line 97
  - is_valid_model_id()
    > function · line 138
  - get_models()
    > function · line 276
  - get_all_model_records()
    > function · line 362
  - get_base_model_tags()
    > function · line 367
  - … (+28 more)
- configs.py
  open-webui-main/backend/open_webui/routers/configs.py · 1034 lines
  - POST /import
  - GET /export
  - GET /namespace/{namespace}
  - POST /interface/visibility
  - GET /connections
  - POST /connections
  - ImportConfigForm
    > class · line 110
  - InterfaceVisibilityForm
    > class · line 146
  - ConnectionsConfigForm
    > class · line 167
  - ConnectorAuthForm
    > class · line 228
  - OAuthClientRegistrationForm
    > class · line 265
  - ToolServerConnection
    > class · line 325
  - ToolServersConfigForm
    > class · line 339
  - MachineConnection
    > class · line 412
  - MachinesConfigForm
    > class · line 431
  - CodeInterpreterConfigForm
    > class · line 680
  - ModelsConfigForm
    > class · line 726
  - SubagentsConfigForm
    > class · line 766
    - normalize_limit()
    - normalize_legacy_unlimited()
  - … (+40 more)
- skills.py
  open-webui-main/backend/open_webui/routers/skills.py · 881 lines
  - GET /
  - GET /owners
  - GET /list
  - GET /export
  - POST /create
  - GET /id/{id}
  - SkillAccessGrantsForm
    > class · line 422
  - SkillVersionUpdateForm
    > class · line 697
  - CloneSkillForm
    > class · line 718
  - LoadUrlForm
    > class · line 787
  - get_skills()
    > function · line 56
  - get_skill_owners()
    > Who owns the skills the workspace list shows, you first, for its owner filter.
  - get_skill_list()
    > function · line 93
  - authorized_skill()
    > function · line 161
  - selected_history()
    > function · line 176
  - export_skills()
    > function · line 184
  - create_new_skill()
    > function · line 237
  - get_skill_by_id()
    > function · line 314
  - … (+18 more)
- calendar.py
  open-webui-main/backend/open_webui/routers/calendar.py · 864 lines
  - GET /
  - POST /create
  - POST /subscribe
  - POST /caldav/discover
  - POST /caldav/connect
  - GET /events
  - CalendarSubscribeForm
    > class · line 232
  - CalDAVAccountForm
    > class · line 283
  - CalDAVCalendarForm
    > class · line 289
  - CalDAVConnectForm
    > class · line 295
  - CalendarAccessGrantsForm
    > class · line 679
  - CalDAVPasswordForm
    > class · line 718
  - check_calendar_permission()
    > Check global feature flag AND per-user permission for calendar access.
  - get_calendars()
    > List user's calendars (owned + shared), each with its owner and whether the user
  - create_calendar()
    > Create a new user calendar.
  - subscribe_calendar()
    > Create a read-only calendar from an iCal link. It is fetched once now, then refreshed in the background.
  - discover_caldav_calendars()
    > List a CalDAV account's calendars, marking the ones already connected. Saves nothing.
  - connect_caldav_calendars()
    > Add the chosen calendars of a CalDAV account. Each is synced once now, then in the background.
  - … (+27 more)
- automations.py
  open-webui-main/backend/open_webui/routers/automations.py · 798 lines
  - GET /list
  - GET /owners
  - GET /models
  - POST /create
  - GET /{id}
  - POST /{id}/update
  - AutomationRunForm
    > class · line 528
  - AutomationAccessGrantsForm
    > class · line 684
  - check_automations_permission()
    > function · line 65
  - can_use_automation_webhooks()
    > function · line 81
  - check_automation_triggers()
    > function · line 90
  - check_automation_expiry()
    > An expiry must be ahead, and not before the first scheduled run.
  - check_automation_access()
    > The owner only: what a run does, since every run uses the owner's account.
  - get_accessible_automation()
    > Read: view it and its runs. Write: rename, reschedule, pause and run it.
  - get_owner_timezone()
    > Schedules follow the owner's timezone, like the scheduler does when it reschedules.
  - check_automation_limits()
    > Enforce global automation limits. Admins bypass all checks.
  - check_automation_folder_access()
    > An automation can live in any folder its creator can write to.
  - check_automation_channel_access()
    > function · line 190
  - … (+18 more)
- system_model.py
  open-webui-main/backend/open_webui/routers/system_model.py · 639 lines
  - GET /config
  - POST /config/update
  - POST /title/completions
  - POST /follow_up/completions
  - POST /tags/completions
  - POST /image_prompt/completions
  - SystemModelConfigForm
    > class · line 125
  - get_config_values()
    > function · line 71
  - config_updates()
    > function · line 76
  - apply_system_model_params()
    > function · line 80
  - get_system_model_generation_config()
    > function · line 87
  - get_system_model_config()
    > function · line 121
  - update_system_model_config()
    > function · line 153
  - generate_title()
    > function · line 162
  - generate_follow_ups()
    > function · line 231
  - generate_chat_tags()
    > function · line 292
  - generate_image_prompt()
    > function · line 351
  - generate_queries()
    > function · line 404
  - … (+3 more)
- tasks.py
  open-webui-main/backend/open_webui/routers/tasks.py · 533 lines
  - GET /
  - GET /assignees
  - GET /tags
  - GET /count
  - POST /create
  - GET /id/{id}
  - TaskResponse
    > class · line 49
  - TaskListResponse
    > class · line 59
  - TaskHistoryResponse
    > class · line 65
  - TaskChatResponse
    > class · line 69
  - TaskTagForm
    > class · line 334
  - TaskTagColorForm
    > class · line 338
  - check_tasks_enabled()
    > function · line 42
  - task_responses()
    > Tasks with their folder, creator and assignee, fetched once for the whole list.
  - get_readable_task()
    > function · line 119
  - get_writable_folder()
    > function · line 128
  - check_status()
    > function · line 135
  - check_assignee()
    > function · line 140
  - … (+17 more)
- videos.py
  open-webui-main/backend/open_webui/routers/videos.py · 451 lines
  - GET /config
  - POST /config/update
  - POST /connections/verify
  - GET /models
  - GET /connections/models
  - POST /generations
  - VideoConnection
    > class · line 57
  - VideosConfig
    > class · line 68
  - CreateVideoForm
    > class · line 174
  - get_video_config_values()
    > function · line 74
  - get_config()
    > function · line 84
  - update_config()
    > function · line 89
  - verify_video_connection()
    > Reach a connection before saving it and list the models it serves.
  - public_video_model()
    > function · line 150
  - get_models()
    > Video models this user can pick from.
  - get_connection_models()
    > Every model the enabled connections offer, whoever may use them, for choosing the default model.
  - generate_videos()
    > function · line 187
  - video_generations()
    > Start a video job, wait for it to finish, and save the finished video as a file.
  - … (+3 more)
- comments.py
  open-webui-main/backend/open_webui/routers/comments.py · 449 lines
  - GET /context
  - GET /mentions
  - GET /
  - POST /
  - GET /{id}
  - GET /{id}/replies
  - ReactionForm
    > class · line 393
  - limit_write()
    > function · line 35
  - changed()
    > function · line 40
  - accessible_comment()
    > function · line 60
  - context()
    > function · line 75
  - mentions()
    > function · line 86
  - list_comments()
    > function · line 122
  - list_resource_comments()
    > function · line 154
  - create_comment()
    > function · line 179
  - get_comment()
    > function · line 233
  - replies()
    > function · line 241
  - reply()
    > function · line 256
  - … (+4 more)
- artifacts.py
  open-webui-main/backend/open_webui/routers/artifacts.py · 404 lines
  - GET /view/{token}/{path:path}
  - GET /search
  - GET /owners
  - POST /create
  - GET /{id}
  - POST /{id}/update
  - ArtifactForm
    > class · line 119
  - ArtifactUpdateForm
    > class · line 177
  - ArtifactFolderIdForm
    > class · line 206
  - ArtifactAccessGrantsForm
    > class · line 230
  - ArtifactViewForm
    > class · line 264
  - ArtifactStateForm
    > class · line 289
  - ArtifactCallForm
    > class · line 306
  - ArtifactVersionUpdateForm
    > class · line 388
  - check_artifacts_enabled()
    > function · line 42
  - get_artifact_with_access()
    > function · line 47
  - get_list_filter()
    > function · line 56
  - get_artifact_view_file()
    > function · line 70
  - … (+18 more)
- templates.py
  open-webui-main/backend/open_webui/routers/templates.py · 236 lines
  > Template management and context-authorized terminal lifecycle operations.
  - GET /connections
  - GET /connections/{connection_id}/status
  - POST /
  - GET /{machine_id}
  - PATCH /{machine_id}
  - DELETE /{machine_id}
  - CreateForm
    > class · line 25
  - ShareForm
    > class · line 31
  - InstanceForm
    > class · line 35
  - path()
    > function · line 41
  - changed()
    > function · line 45
  - management_connections()
    > function · line 55
  - connection_status()
    > function · line 70
  - create_template()
    > function · line 78
  - get_template()
    > function · line 98
  - update_template()
    > function · line 104
  - delete_template()
    > function · line 112
  - get_shares()
    > function · line 122
  - … (+9 more)
- canvases.py
  open-webui-main/backend/open_webui/routers/canvases.py · 214 lines
  - GET /search
  - GET /owners
  - POST /create
  - GET /{id}
  - GET /{id}/refs
  - POST /{id}/update
  - CanvasResponse
    > class · line 126
  - CanvasFolderIdForm
    > class · line 162
  - CanvasAccessGrantsForm
    > class · line 186
  - check_canvas_enabled()
    > function · line 26
  - get_canvas_with_access()
    > function · line 36
  - search_canvases()
    > function · line 46
  - get_canvas_owners()
    > Who owns the canvases the list shows, you first, for its owner filter.
  - create_canvas()
    > function · line 113
  - get_canvas_by_id()
    > function · line 131
  - get_canvas_refs()
    > The live state of the tasks, notes, chats and people the canvas points at, as this user may see them.
  - update_canvas_by_id()
    > function · line 149
  - update_canvas_folder_id_by_id()
    > function · line 167
  - … (+2 more)
- auths.py
  open-webui-main/backend/open_webui/routers/auths.py · 1966 lines
  - GET /
  - POST /update/profile
  - POST /update/timezone
  - POST /update/password
  - POST /ldap
  - POST /reauth/options
  - UpdateTimezoneForm
    > class · line 278
  - ReauthenticateForm
    > class · line 689
  - AdminConfig
    > class · line 1302
    - empty_is_unset()
    - validate_i18n()
  - LdapServerConfig
    > class · line 1471
  - LdapConfigForm
    > class · line 1527
  - OAuthConfigForm
    > All OAuth/OIDC settings exposed to the admin panel.
  - OAuthConfigResponse
    > class · line 1673
  - TokenExchangeForm
    > class · line 1763
  - get_config_values()
    > function · line 204
  - config_updates()
    > function · line 209
  - get_session_user()
    > function · line 214
  - update_profile()
    > function · line 248
  - … (+37 more)
- users.py
  open-webui-main/backend/open_webui/routers/users.py · 1468 lines
  - GET /
  - GET /all
  - GET /search
  - GET /groups
  - GET /permissions
  - GET /default/permissions
  - WorkspacePermissions
    > class · line 229
  - SharingPermissions
    > class · line 246
  - AccessGrantsPermissions
    > class · line 270
  - ChatPermissions
    > class · line 276
  - FeaturesPermissions
    > class · line 303
  - SettingsPermissions
    > class · line 325
  - UserPermissions
    > class · line 329
  - UserUsageTotals
    > class · line 338
  - UserUsageHeatmapEntry
    > class · line 355
  - UserUsageModelEntry
    > class · line 363
  - UserUsageToolEntry
    > class · line 371
  - UserUsageInsights
    > class · line 376
  - … (+49 more)
- … and 17 more files

## Audio
2 files · 44 symbols · open-webui-main/backend/open_webui/routers/audio/
[Related: Open Webui / Utils]
[Related: Open Webui Main / Backend / Open Webui]
[Related: Models]
- __init__.py
  open-webui-main/backend/open_webui/routers/audio/__init__.py · 1746 lines
  > Audio router — TTS speech synthesis and STT transcription endpoints.
  - GET /config
  - POST /config/update
  - POST /speech
  - POST /transcriptions
  - GET /models
  - GET /voices
  - TTSConfigForm
    > class · line 272
  - STTConfigForm
    > class · line 289
  - RealtimeConfigForm
    > class · line 309
  - AudioConfigUpdateForm
    > class · line 322
  - get_config_values()
    > function · line 132
  - config_updates()
    > function · line 137
  - run_ffmpeg()
    > function · line 141
  - is_audio_conversion_required()
    > Check if the given audio file needs conversion to mp3.
  - convert_audio_to_mp3()
    > Convert audio file to mp3 format.
  - convert_audio_to_wav()
    > Convert audio to 16 kHz mono WAV.
  - transcode_audio_to_mp3()
    > Transcode audio bytes to MP3 if the Content-Type indicates a non-MP3 format.
  - set_faster_whisper_model()
    > function · line 248
  - … (+26 more)
- realtime.py
  open-webui-main/backend/open_webui/routers/audio/realtime.py · 604 lines
  > Authenticated, constrained WebSocket transport for Bridge calls.
  - CallProtocol
    > Connection-local IDs and the client command allowlist; never forwards session settings.
    - observe()
    - command()
  - realtime_call()
    > function · line 363
  - _get_realtime_connection()
    > function · line 313

## Open Webui / Utils
70 files · 1110 symbols · open-webui-main/backend/open_webui/utils/
[Related: Models]
[Related: Open Webui Main / Backend / Open Webui]
[Related: Routers]
- auth.py
  open-webui-main/backend/open_webui/utils/auth.py · 853 lines
  - RateLimitFilter
    > Limit a logger to one record per interval per process.
    - filter()
  - verify_signature()
    > Verifies the HMAC signature of the received payload.
  - override_static()
    > function · line 72
  - get_license_data()
    > function · line 85
  - get_password_hash()
    > Hash a password using the configured algorithm in a thread pool.
  - validate_password()
    > function · line 186
  - verify_password()
    > Verify a password using the algorithm encoded in its hash.
  - create_token()
    > function · line 227
  - decode_token()
    > function · line 241
  - get_token_user()
    > Only access tokens can authenticate ordinary HTTP and socket requests.
  - is_recent_auth()
    > function · line 278
  - verified_auth_time()
    > function · line 282
  - … (+21 more)
- json_codec.py
  open-webui-main/backend/open_webui/utils/json_codec.py · 49 lines
  > The app-wide JSON codec, selected by the ``ENABLE_JITER`` env var.
  - JiterCodec
    > stdlib-``json``-compatible codec that parses with jiter.
    - loads()
  - dumps_bytes()
    > JSON as UTF-8 bytes.
- misc.py
  open-webui-main/backend/open_webui/utils/misc.py · 1559 lines
  - deep_update()
    > function · line 33
  - merge_model_params()
    > function · line 42
  - get_response_error_detail()
    > function · line 51
  - get_allow_block_lists()
    > function · line 85
  - is_string_allowed()
    > Checks if a string is allowed based on the provided filter list.
  - as_network()
    > A filter entry read as an address range, or None when the entry names a host instead.
  - is_host_allowed()
    > Allow/block a hostname (or list of hostnames / resolved IPs) against a
  - is_host_blocked()
    > Whether a host or resolved address matches a block entry, ignoring any allow entries.
  - is_empty_reply()
    > An assistant reply with nothing in it, such as a failed one. Requests leave these out.
  - get_message_list()
    > Reconstructs a list of messages in order up to the specified message_id.
  - get_messages_content()
    > function · line 234
  - get_last_user_message_item()
    > function · line 238
  - … (+59 more)
- headers.py
  open-webui-main/backend/open_webui/utils/headers.py · 260 lines
  - normalize_bearer_token()
    > function · line 33
  - bearer_auth_header()
    > function · line 37
  - get_json_bearer_headers()
    > function · line 42
  - include_user_info_headers()
    > Forward user identity to external backends: signed JWT in
  - custom_headers_require_user_groups()
    > function · line 93
  - get_user_groups_for_custom_headers()
    > Fetch the user's groups only when a header value actually references a groups placeholder.
  - get_custom_headers()
    > function · line 115
  - parse_custom_headers()
    > function · line 120
  - get_headers_and_cookies()
    > function · line 180
  - get_microsoft_entra_id_token_provider()
    > function · line 242
  - get_microsoft_entra_id_access_token()
    > Get Microsoft Entra ID access token using DefaultAzureCredential for Azure OpenAI.
  - _mint_forward_user_jwt()
    > function · line 46
- session_pool.py
  open-webui-main/backend/open_webui/utils/session_pool.py · 181 lines
  > Shared aiohttp ClientSession pool.
  - RuntimeResolver
    > class · line 58
    - resolve()
    - close()
  - get_client_timeout()
    > function · line 90
  - get_session()
    > Return the shared aiohttp ClientSession, creating it lazily.
  - close_session()
    > Close the shared session. Called during application shutdown.
  - cleanup_response()
    > Release and close an aiohttp response, optionally closing the session.
  - stream_wrapper()
    > Wrap a stream to ensure cleanup happens even if streaming is interrupted.
- models.py
  open-webui-main/backend/open_webui/utils/models.py · 613 lines
  - public_model_params()
    > function · line 34
  - fetch_ollama_models()
    > function · line 59
  - fetch_openai_models()
    > function · line 77
  - get_all_base_models()
    > function · line 82
  - publish_model_availability_events()
    > function · line 93
  - get_all_models()
    > function · line 120
  - add_tether_model()
    > `models` (default: the shared models), plus the user's own model `model_id` when it is one.
  - check_model_access()
    > function · line 519
  - get_filtered_models()
    > function · line 569
- sessions.py
  open-webui-main/backend/open_webui/utils/sessions.py · 290 lines
  > Issue and rotate credentials for human sessions. Only native clients receive credentials in JSON.
  - digest()
    > function · line 29
  - require_bearer_sessions()
    > function · line 33
  - session_max_age_seconds()
    > function · line 38
  - session_expiry()
    > Set the deadline once, when the session is issued.
  - credentials()
    > function · line 54
  - start_session()
    > function · line 88
  - set_browser_cookies()
    > function · line 112
  - clear_browser_cookies()
    > function · line 131
  - has_session_cookie()
    > function · line 136
  - is_browser_request()
    > function · line 140
  - same_origin()
    > function · line 150
  - require_same_origin()
    > function · line 163
  - … (+5 more)
- oauth.py
  open-webui-main/backend/open_webui/utils/oauth.py · 2722 lines
  - OAuthLoginClient
    > Authlib client that also verifies ID tokens signed with the client secret.
    - parse_id_token()
  - OAuthClientMetadata
    > class · line 128
  - OAuthClientInformationFull
    > class · line 136
  - ProtectedResourceMetadata
    > RFC 9728 Protected Resource Metadata fields relevant to OAuth flows.
    - get_discovery_urls()
      > Build all candidate OAuth discovery URLs from this metadata and the server URL.
  - OAuthSessionRefresher
    > class · line 964
    - _refresh_token()
      > Refresh an OAuth token if needed, with concurrency protection.
  - OAuthClientManager
    > class · line 1014
    - add_client()
    - ensure_client_from_config()
      > Lazy-load an OAuth client from the current TOOL_SERVER_CONNECTIONS
    - remove_client()
    - get_client()
    - get_client_info()
    - get_server_metadata_url()
    - get_oauth_token()
      > Get a valid OAuth token for the user, automatically refreshing if needed.
    - handle_authorize()
    - … (+3 more)
  - OAuthManager
    > class · line 1528
    - initialize()
    - get_client()
    - get_server_metadata_url()
    - get_oauth_token()
      > Get a valid OAuth token for the user, automatically refreshing if needed.
    - get_user_role()
    - update_user_role_from_oauth()
    - update_user_groups()
    - handle_login()
    - … (+6 more)
  - get_system_oauth_token()
    > Get the system OAuth token for a user.
  - get_oauth_runtime_config()
    > function · line 262
  - encrypt_data()
    > Encrypt data for storage
  - decrypt_data()
    > Decrypt data from storage
  - is_in_blocked_groups()
    > Check if a group name matches any blocked pattern.
  - … (+23 more)
- chat_id.py
  open-webui-main/backend/open_webui/utils/chat_id.py · 50 lines
  - is_saved_chat_id()
    > function · line 15
  - is_temporary_chat_id()
    > function · line 19
  - get_temporary_chat_session_id()
    > function · line 23
  - folder_session_id()
    > function · line 40
  - get_folder_id_of_session()
    > The folder of a person's folder session id; None when it is not theirs.
- tools.py
  open-webui-main/backend/open_webui/utils/tools.py · 2494 lines
  - build_tool_server_headers()
    > Build auth headers and cookies for a tool server connection.
  - connect_mcp_server()
    > Resolve an MCP server connection, authenticate, and return (client, tool_specs).
  - find_tool()
    > The tool "namespace.name" means for this user, and an MCP tool's own definition.
  - call_tool_source()
    > Call a tool saved by `find_tool`, as this user. Returns JSON values.
  - get_async_tool_function_and_apply_extra_params()
    > function · line 370
  - get_updated_tool_function()
    > function · line 443
  - guard_tool_enabled()
    > function · line 459
  - get_tools()
    > Load tools for the given tool_ids, checking access control.
  - is_file_context_enabled()
    > function · line 730
  - get_attached_knowledge()
    > function · line 738
  - get_builtin_tools()
    > Get built-in tools for native function calling.
  - parse_description()
    > Parse a function's docstring to extract the description.
  - … (+29 more)
- plugin.py
  open-webui-main/backend/open_webui/utils/plugin.py · 599 lines
  - resolve_valves_schema_options()
    > Resolve dynamic options in a Valves schema.
  - extract_frontmatter()
    > Extract frontmatter as a dictionary from the provided content string.
  - upgrade_source()
    > Replace the import paths in the content, and write plain def tool methods and function hooks as async def.
  - require_async_methods()
    > Reject tools and functions whose entry points are not async def.
  - load_tool_module_by_id()
    > Prepare a Tool instance, frontmatter, and Python module without changing the live cache.
  - load_function_module_by_id()
    > Prepare a Function instance, type, frontmatter, and Python module without publishing it.
  - get_tools_cache()
    > function · line 394
  - get_tool_contents_cache()
    > function · line 398
  - get_functions_cache()
    > function · line 402
  - get_function_contents_cache()
    > function · line 406
  - get_tool_sandbox_engine()
    > The engine workspace tools run in, or None when the sandbox is off and they run with exec.
  - sync_tool_sandbox_engine()
    > Empty this worker's tool caches when the sandbox engine changed, so no tool keeps its old runtime.
  - … (+7 more)
- redis.py
  open-webui-main/backend/open_webui/utils/redis.py · 352 lines
  > Redis connection utilities.
  - SentinelRedisProxy
    > Transparent proxy that re-resolves the Sentinel master on connection errors.
    - _resolve_master()
      > Ask Sentinel for the current master connection.
    - _clear_master()
    - _should_retry()
    - _log_retry()
    - _log_exhausted()
    - _wrap_async()
    - _wrap_async_gen()
    - _wrap_async_call()
    - … (+1 more)
  - parse_redis_url()
    > Break a ``redis://`` URL into its parts: service, port, db, username, password.
  - get_sentinels_from_env()
    > Turn a comma-separated host string into ``((host, port), …)``.
  - build_sentinel_url()
    > Construct a ``redis+sentinel://`` connection string.
  - build_sentinel_kwargs()
    > Kwargs for the Sentinel connections: ``base_url`` credentials plus the ``socket_*`` options.
  - get_redis_client()
    > Create a Redis connection using settings from environment variables.
  - get_redis_connection()
    > Return a cached Redis connection (or create one).
  - _socket_options()
    > Collect optional socket-level kwargs once instead of repeating them.
  - _build_sentinel()
    > Create a SentinelRedisProxy from a redis URL and sentinel list.
- validate.py
  open-webui-main/backend/open_webui/utils/validate.py · 123 lines
  > Validation utilities for user-supplied input.
  - validate_image_url()
    > Validate profile image URLs or canonical file URLs for model backgrounds.
  - validate_background_image()
    > function · line 106
- tool_search.py
  open-webui-main/backend/open_webui/utils/tool_search.py · 585 lines
  > Tool search: large tool schemas are left out of the provider `tools` array. Fixed discovery instructions
  - ToolSearchError
    > A search error whose message is safe to return to the model.
  - get_tool_search_config()
    > Tool search settings, or None when the feature is off.
  - select_deferred_tools()
    > Sorted names of tools whose schema exceeds the threshold and that are not always loaded.
  - build_deferred_tools_listing()
    > One line per deferred tool, in sorted order so the prompt stays identical while the set is unchanged.
  - apply_tool_search()
    > Add discovery and dispatch when tools can be deferred; return names to omit from provider tools.
  - split_tool_call_batches()
    > Stage batch members as ordinary calls so approvals and execution remain per tool.
  - resolve_tool_call()
    > Unwrap our dispatcher in place, retaining the provider call for history replay. Never execute here.
  - strip_deferred_tools_manifest()
    > Remove the manifest from a system prompt that is reused by a request which builds its own.
  - tokenize()
    > Lowercase, stemmed word tokens split on camelCase boundaries, with CJK runs split into character bigrams.
  - search_deferred_tools()
    > Rank candidate tools (name -> spec) against the query; an exact tool name wins outright.
  - validate_decisions_config()
    > function · line 309
  - semantic_tool_text()
    > function · line 330
  - … (+9 more)
- tether.py
  open-webui-main/backend/open_webui/utils/tether.py · 904 lines
  > Ephemeral reverse connections and streaming service transport.
  - RelayInterrupted
    > class · line 37
    - result()
  - Stream
    > class · line 145
    - set_timeout()
    - send()
    - feed()
    - fail()
    - receive()
    - consumed()
    - close()
    - _cleanup()
  - Connection
    > A Tether socket held by this worker.
    - full()
    - send()
    - forward()
    - disconnect()
    - close()
    - _forward()
  - Hub
    > class · line 327
    - channel()
    - key()
    - start()
    - listen()
    - deliver()
      > Accept a frame another worker sent to a Tether socket held here.
    - reject()
      > Fail a remote stream at once instead of leaving it to time out.
    - presence()
    - presences()
    - … (+4 more)
  - Operation
    > class · line 639
  - RelayResponse
    > class · line 655
    - iter_any()
    - iter_chunked()
    - iter_chunks()
    - read()
    - text()
    - json()
    - close()
  - RelaySocket
    > class · line 715
    - send_bytes()
    - send_str()
    - send()
    - close()
  - RelayClient
    > aiohttp-like client for `tether://<device>/<path>` URLs, served by one of the device's services.
    - close()
    - request()
    - ws_connect()
    - _open()
    - _retrying()
      > Repeat a safe request once when Tether dropped before any response arrived.
    - _request()
  - get_services()
    > function · line 54
  - get_max_concurrent_streams()
    > Tether's stated stream limit, bounded so each open stream can hold a full window.
  - get_connections()
    > Connections the user added in Tether. Each is a relay service of its own, like `open_terminal`;
  - get_tether_connections()
    > (presence, connection) pairs of this type across the user's online devices.
  - … (+7 more)
- payload.py
  open-webui-main/backend/open_webui/utils/payload.py · 566 lines
  - apply_model_controls()
    > Expand approved choices into ordinary Custom Params before normal request processing.
  - apply_chat_model_params()
    > Prepare the provider request and return the settings used to process its reply.
  - resolve_system_prompt()
    > function · line 55
  - apply_system_prompt_to_body()
    > function · line 87
  - apply_model_params_to_body()
    > function · line 107
  - apply_params_to_form_data()
    > function · line 123
  - remove_open_webui_params()
    > Removes OpenWebUI specific parameters from the provided dictionary.
  - apply_model_params_to_body_openai()
    > function · line 204
  - apply_model_params_to_body_ollama()
    > function · line 238
  - convert_chat_completions_messages_to_ollama()
    > function · line 318
  - convert_chat_completions_payload_to_ollama()
    > Converts a payload formatted for OpenAI's API to be compatible with Ollama's API endpoint for chat completions.
  - convert_embedding_payload_openai_to_ollama()
    > Convert an embeddings request payload from OpenAI format to Ollama format.
  - … (+1 more)
- subagents.py
  open-webui-main/backend/open_webui/utils/subagents.py · 1176 lines
  - get_subagent_models()
    > function · line 65
  - build_internal_request()
    > Build an internal ASGI Request carrying the browser origin from source or webui.url.
  - queue_user_message()
    > Queue a message at the end of the chat, which may have moved on since the browser loaded it. It is answered
  - is_read_while_working()
    > function · line 186
  - get_queued_messages()
    > The messages added under a running reply for it to read, oldest first.
  - has_upcoming_reply()
    > Whether this reply is followed by another without the user writing: a subagent or a command has yet to
  - insert_queued_turn()
    > Replace queued messages the running agent has been given with one message, and start the reply after it.
  - get_pending_run()
    > The settings a turn started for pending messages takes from the turn before it.
  - process_pending_internal_messages()
    > Answer pending messages once the chat is idle. With reply_id, answer only the messages queued under that
  - insert_internal_message()
    > Add a message the user did not write after the chat's latest reply, and answer it once the chat is idle.
  - watch_process()
    > List a command that outlasted its call under its chat until insert_process_message posts its result.
  - list_processes()
    > The commands a chat is waiting on, oldest first.
  - … (+3 more)
- automations.py
  open-webui-main/backend/open_webui/utils/automations.py · 1169 lines
  > Automation utilities and unified scheduler.
  - schedule_next_run()
    > function · line 79
  - schedule_next_run_at()
    > A next run asked for by code or a run, as the timer tool's `at` takes it, no sooner than automations may run.
  - schedule_next_runs()
    > function · line 94
  - automation_worker_loop()
    > Deprecated alias — use scheduler_worker_loop.
  - scheduler_worker_loop()
    > Unified background scheduler for all time-based work.
  - validate_automation_machine()
    > function · line 242
  - execute_automation()
    > `trigger` is what started the run: schedule, webhook or manual. A webhook's variables are its body.
  - get_automation_builtins()
    > The built-ins the owner gets in chat that work without one.
  - get_automation_tools()
    > The tools a program calls, as `call_tool("namespace.name", {...})` with a literal path.
  - execute_automation_code()
    > Run a code action once in the Monty sandbox. It reaches nothing but the tools it was approved for.
  - _build_request()
    > Build a minimal ASGI Request for chat_completion.
  - _resolve_model_defaults()
    > function · line 205
  - … (+6 more)
- response.py
  open-webui-main/backend/open_webui/utils/response.py · 891 lines
  - usage_counter()
    > function · line 12
  - normalize_usage()
    > Keep measured zero distinct from missing usage across provider formats.
  - get_response_usage()
    > Read a completion's usage, with llama.cpp timings folded in.
  - merge_usage()
    > Merge usage payloads from multiple model calls into one cumulative usage dict.
  - update_usage_snapshot()
    > Usage events within one provider call are snapshots, not extra model calls.
  - convert_ollama_tool_call_to_chat_completions()
    > function · line 178
  - convert_ollama_usage_to_chat_completions()
    > function · line 195
  - convert_responses_usage_to_chat_completions()
    > function · line 252
  - get_responses_finish_reason()
    > function · line 261
  - convert_ollama_response_to_chat_completions()
    > function · line 268
  - convert_ollama_stream_to_chat_completions()
    > function · line 288
  - convert_responses_stream_to_chat_completions()
    > Convert line-framed Responses SSE after internal filters; pass other streams through.
  - … (+6 more)
- inbox.py
  open-webui-main/backend/open_webui/utils/inbox.py · 556 lines
  > Resource-aware producers and reads for the general inbox.
  - source_models()
    > function · line 11
  - validate_source()
    > function · line 33
  - resource_access()
    > Config and groups behind resource_queries, loaded once for any number of users.
  - resource_queries()
    > One set of indexed permission subqueries, shared by listing, counts and writes.
  - eligible_recipients()
    > function · line 205
  - visible_clause()
    > function · line 242
  - chat_message_text()
    > function · line 298
  - hydrate()
    > Fetch each actor/resource/object type once, never once per notification.
  - mentioned_users()
    > function · line 387
  - comment_notifications()
    > function · line 393
  - channel_notifications()
    > function · line 418
  - consume_event()
    > Transactional inbox consumer; source producers publish facts, not recipients.
- audit.py
  open-webui-main/backend/open_webui/utils/audit.py · 365 lines
  - AuditLogEntry
    > class · line 28
  - AuditLevel
    > class · line 46
  - AuditLogger
    > A helper class that encapsulates audit logging functionality. It uses Loguru’s logger with an auditable binding to ensure that audit log en…
    - write()
  - AuditContext
    > Captures and aggregates the HTTP request and response bodies during the processing of a request. It ensures that only a configurable maximu…
    - add_request_chunk()
    - add_response_chunk()
  - AuditLoggingMiddleware
    > ASGI middleware that intercepts HTTP requests and responses to perform audit logging. It captures request/response bodies (depending on aud…
    - _audit_context()
      > async context manager that ensures that an audit log entry is recorded after the request is processed.
    - _get_authenticated_user()
    - _should_skip_auditing()
    - _capture_request()
    - _capture_response()
    - _log_audit_entry()
  - set_audit_model()
    > Set the model on the request's audit entry. The first call wins, so models run along the way don't replace it.
  - log_model_usage()
    > Write a model call's usage separately from its originating HTTP request.
  - redact_secrets()
    > function · line 149
- recurrence.py
  open-webui-main/backend/open_webui/utils/recurrence.py · 212 lines
  > Recurrence calculations isolated from application/DB imports for worker processes.
  - RecurrenceEvaluationTimeout
    > The evaluation budget expired; the schedule may still have occurrences.
  - evaluate_recurrence()
    > Run *func* in a worker process, raising RecurrenceEvaluationTimeout past the time limit.
  - localize_rrule()
    > Rewrite a zoned DTSTART (UTC "Z" or TZID) in the user's local time, which is how schedules are read.
  - validate_rrule()
    > Raise ValueError if the RRULE is malformed or exhausted.
  - next_run_ns()
    > Next occurrence as epoch nanoseconds, respecting user timezone.
  - schedule_start_ns()
    > DTSTART the scheduler anchors the rule to, as epoch nanoseconds.
  - next_n_runs_ns()
    > Compute next N occurrences for UI preview.
  - rrule_interval_seconds()
    > Approximate interval between recurrences in seconds.
  - _resolve_tz()
    > Safely resolve a timezone string to ZoneInfo.
  - _parse_rule()
    > Parse RRULE with clock-aligned DTSTART for sub-daily frequencies.
  - _next_occurrences()
    > function · line 93
- mfa.py
  open-webui-main/backend/open_webui/utils/mfa.py · 458 lines
  > Authenticator state and short-lived challenges stored on the credential row.
  - MfaConfigForm
    > class · line 39
  - get_mfa_config()
    > function · line 45
  - is_mfa_required()
    > function · line 52
  - cipher()
    > function · line 60
  - decrypt_secret()
    > function · line 72
  - token_hash()
    > function · line 79
  - matching_step()
    > function · line 83
  - recovery_codes()
    > function · line 94
  - record_mfa_event()
    > function · line 99
  - get_auth()
    > function · line 123
  - save_mfa()
    > function · line 133
  - limit_account()
    > function · line 145
  - … (+14 more)
- chat.py
  open-webui-main/backend/open_webui/utils/chat.py · 337 lines
  - get_temporary_chat()
    > function · line 55
  - register_temporary_chat_session()
    > Only an authenticated live socket can create or reattach its user's chat.
  - dispatch_chat_completion()
    > function · line 107
  - generate_chat_completion()
    > function · line 251
  - chat_completed()
    > function · line 279
  - _temporary_chat_key()
    > function · line 51
- chat_variables.py
  open-webui-main/backend/open_webui/utils/chat_variables.py · 302 lines
  - ChatVariablesError
    > class · line 16
  - split_properties()
    > function · line 20
  - is_nested_too_deep()
    > function · line 61
  - parse_json_value()
    > function · line 73
  - parse_variable_definition()
    > function · line 87
  - get_chat_variables_schema()
    > function · line 140
  - collect_chat_variable_fields()
    > function · line 155
  - normalize_chat_variables()
    > function · line 184
  - normalize_user_variables()
    > function · line 190
  - validate_user_variables()
    > function · line 196
  - validate_chat_variables()
    > function · line 220
  - render_chat_variables()
    > function · line 267
  - … (+2 more)
- skill_files.py
  open-webui-main/backend/open_webui/utils/skill_files.py · 519 lines
  > Portable skill snapshots. Paths are virtual; packages are never extracted to disk.
  - SkillFile
    > class · line 234
  - SkillFileOperation
    > class · line 241
  - skill_content_page()
    > function · line 34
  - bounded_skill_manifest()
    > function · line 46
  - iter_skill_headings()
    > function · line 60
  - grep_skill_content()
    > function · line 100
  - skill_overview()
    > function · line 205
  - format_skill_content()
    > function · line 224
  - validate_path()
    > function · line 249
  - file_bytes()
    > function · line 257
  - encode_file()
    > function · line 263
  - validate_files()
    > function · line 273
  - … (+8 more)
- task.py
  open-webui-main/backend/open_webui/utils/task.py · 452 lines
  - get_system_model_id()
    > function · line 17
  - prompt_variables_template()
    > function · line 40
  - prompt_template()
    > function · line 46
  - replace_prompt_variable()
    > function · line 120
  - truncate_content()
    > Truncate a string to max_chars using the specified mode.
  - apply_content_filter()
    > Apply a content filter to each message's content.
  - replace_messages_variable()
    > function · line 209
  - rag_template()
    > function · line 277
  - render_template()
    > Fill {{prompt}}, {{MESSAGES}} and user variables in a task template.
  - title_generation_template()
    > function · line 323
  - follow_up_generation_template()
    > function · line 327
  - parse_follow_ups()
    > function · line 360
  - … (+7 more)
- tool_calling.py
  open-webui-main/backend/open_webui/utils/tool_calling.py · 346 lines
  > Tool-call parsing, validation, and repetition checks.
  - add_tool_call_metadata()
    > Extend request-local schemas; markers identify metadata owned by the application.
  - strip_tool_approval_prompt()
    > Remove request-specific approval instructions before rebuilding or reusing a prompt.
  - set_tool_call_metadata()
    > Copy application-owned display metadata, never trusting provider annotations.
  - parse_arguments()
    > Accept complete JSON or JSON-compatible Python literals, never invent missing values.
  - normalize_arguments()
    > function · line 206
  - split_tool_calls()
    > Split complete concatenated objects, preserving each requested call.
  - recover_tool_calls()
    > Recover a message consisting ONLY of complete call wrappers; examples and prose stay text.
  - tool_call_key()
    > Compare calls by name and arguments, independently of provider IDs.
  - tool_repetition_error()
    > Stop unchanged retries after two consecutive failures; successful polls can repeat.
  - prepare_tool_call()
    > Normalize a call before approval; return an actionable error for the model.
  - final_answer_payload()
    > Make one OpenAI-compatible continuation request with tool calls turned off.
  - _check_json_value()
    > function · line 149
  - … (+2 more)
- middleware.py
  open-webui-main/backend/open_webui/utils/middleware.py · 7304 lines
  - normalize_messages_for_model()
    > function · line 259
  - publish_chat_finished_event()
    > function · line 265
  - publish_chat_failed_event()
    > function · line 316
  - output_id()
    > Generate OR-style ID: prefix + 24-char hex UUID.
  - build_machine_file_tool_result()
    > function · line 368
  - tool_result_content()
    > function · line 414
  - append_to_text_field()
    > function · line 422
  - merge_streamed_reasoning_details()
    > function · line 437
  - get_citation_source_from_tool_result()
    > Parse a tool's result and convert it to source dicts for citation display.
  - get_response_completion_event_data()
    > Build the data payload for response:completion events.
  - get_citation_ids()
    > Number a source's documents for citation and save the numbers with it.
  - split_paragraphs()
    > Split text into the paragraphs a model can cite, as (start, end) offsets.
  - … (+52 more)
- canvases.py
  open-webui-main/backend/open_webui/utils/canvases.py · 1635 lines
  > Canvas edits and reads, shared by the canvas router and the model's canvas tools.
  - CanvasOperationError
    > class · line 98
  - path_strokes()
    > SVG path data as strokes, one for each part the pen draws without lifting.
  - marked_id()
    > The id of the element a drawing marks and follows.
  - refit_ink()
    > Move and stretch drawings with the elements they mark. Keep in step with refitInk in elements.ts.
  - apply_operations()
    > Apply every operation or none: the new canvas data and, per operation, what it did.
  - place_files()
    > Copy each image the operations place to this canvas, so everyone who can open the canvas sees it.
  - needs_place()
    > A box, ref, image or group with no position yet; ink and free arrow ends always have one.
  - place_unplaced()
    > Give every node still waiting for a place one, beside what is already placed.
  - parse_mermaid()
    > A flowchart or sequence diagram as nodes and edges, without positions: the canvas lays them out.
  - read_canvas_data()
    > The canvas as people see it now: the live document while it is open, else the stored one.
  - write_canvas()
    > function · line 1012
  - describe_ink()
    > Where a stroke or line sits, by the elements it touches: plain geometry, no tuned distances.
  - … (+28 more)
- … and 40 more files

## Encryption
1 file · 25 symbols · open-webui-main/crypto/encryption/src/
- lib.rs
  open-webui-main/crypto/encryption/src/lib.rs · 268 lines
  - Identity
    > (derive(Clone, Debug, Serialize, Deserialize, PartialEq, Eq))
  - Binding
    > (derive(Clone, Deserialize))
  - Session
    > (wasm_bindgen)
  - err()
    > function · line 15
  - require()
    > function · line 16
  - encode()
    > function · line 17
  - decode()
    > function · line 18
  - identity()
    > function · line 30
  - check()
    > function · line 34
  - roster()
    > function · line 40
  - new()
    > (wasm_bindgen(constructor))
  - public_key()
    > function · line 78
  - … (+13 more)

## Scripts
6 files · 19 symbols · open-webui-main/scripts/
[Related: Open Webui / Utils]
[Related: Routers]
[Related: Src / Open Webui Main / Open Webui Main]
- build-info.js
  open-webui-main/scripts/build-info.js · 44 lines
  - resolveBuildInfo()
    > function · line 6
    - git()
- third-party-notices.js
  open-webui-main/scripts/third-party-notices.js · 116 lines
  - resolveThirdPartyNotices()
    > Third-party code shipped in Open WebUI: `notices` are shown in Settings > About, and
    - read()
    - header()
- prepare-pyodide.js
  open-webui-main/scripts/prepare-pyodide.js · 258 lines
  - initNetworkProxyFromEnv()
    > Loading network proxy configurations from the environment variables.
  - downloadPackages()
    > function · line 74
  - copyPyodide()
    > function · line 132
  - downloadPyPIWheels()
    > Download pure-Python wheels from PyPI and save them into static/pyodide/.
  - verifyBundledWheels()
    > A package with no bundled wheel is installed from PyPI in the user's browser instead.
- encryption/build.py
  open-webui-main/scripts/encryption/build.py · 139 lines
  > Manual artifact release only; never invoked by the application build.
  - run()
    > function · line 17
  - download()
    > function · line 55
- i18n/check.mjs
  open-webui-main/scripts/i18n/check.mjs · 127 lines
  - interpolation()
    > @param {string} text */
  - validateTranslation()
    > @param {string} key
  - repairTranslation()
    > @param {string} key @param {unknown} value @param {string} source */
  - checkCatalogs()
    > @param {string} directory @param {boolean} fix */
    - readCatalog()
      > @param {string} locale @returns {Record<string, string>} */
- encryption/artifact.mjs
  open-webui-main/scripts/encryption/artifact.mjs · 75 lines
  - hash()
    > function · line 9
  - files()
    > function · line 10

## Open Webui Main / Open Webui Main
5 files · 36 symbols · open-webui-main/src/
[Related: Src / Open Webui Main / Open Webui Main]
[Related: Src / Lib / Open Webui Main / Utils]
[Related: Routers]
- lib/apis/index.ts
  open-webui-main/src/lib/apis/index.ts · 1381 lines
  - getModels()
    > Let every request reach its destination,
  - unloadModel()
    > function · line 66
  - chatCompleted()
    > function · line 108
  - chatAction()
    > function · line 147
  - cancelRun()
    > function · line 180
  - cancelRunsByChatId()
    > function · line 212
  - getRunIdsByChatId()
    > function · line 247
  - resumeTemporaryChat()
    > function · line 281
  - getSystemModelConfig()
    > function · line 297
  - updateSystemModelConfig()
    > function · line 325
  - generateTitle()
    > function · line 358
  - generateTags()
    > function · line 430
  - … (+22 more)
- lib/constants/permissions.ts
  open-webui-main/src/lib/constants/permissions.ts · 94 lines
- routes/(app)/folders/(folderId)/+page.ts
  open-webui-main/src/routes/(app)/folders/(folderId)/+page.ts · 18 lines
  - load()
    > function · line 6
- routes/(app)/home/+page.ts
  open-webui-main/src/routes/(app)/home/+page.ts · 7 lines
  - load()
    > function · line 4
- routes/+layout.js
  open-webui-main/src/routes/+layout.js · 6 lines

## Open Webui Main / Open Webui Main
7 files · 29 symbols · open-webui-main/src/
[Related: Encryption]
- lib/encryption/client.ts
  open-webui-main/src/lib/encryption/client.ts · 498 lines
  - Conversation
    > class · line 76
    - update()
    - crypto()
    - send()
    - members()
    - activate()
    - receive()
    - append()
    - application()
    - … (+5 more)
  - enter()
    > function · line 38
  - consumeEntry()
    > function · line 41
  - canUseEncryption()
    > function · line 46
  - connected()
    > function · line 59
  - request()
    > function · line 62
- lib/dayjs.js
  open-webui-main/src/lib/dayjs.js · 133 lines
  - getDayjsLocale()
    > @param {string | undefined} language */
  - loadDayjsLocale()
    > Load the locale for a language, then return the name to pass to dayjs.locale().
- lib/shortcuts.ts
  open-webui-main/src/lib/shortcuts.ts · 605 lines
  - isConfigurableShortcut()
    > function · line 169
  - loadKeybindings()
    > function · line 173
  - resetKeybindings()
    > function · line 187
  - eventToChord()
    > function · line 193
  - formatChordPart()
    > function · line 228
  - formatChord()
    > function · line 255
  - buildReverseLookup()
    > function · line 261
  - matchKeybinding()
    > function · line 270
- lib/constants.ts
  open-webui-main/src/lib/constants.ts · 144 lines
- lib/types/index.ts
  open-webui-main/src/lib/types/index.ts · 69 lines
- lib/encryption/worker.ts
  open-webui-main/src/lib/encryption/worker.ts · 43 lines
- lib/index.ts
  open-webui-main/src/lib/index.ts · 2 lines

## Open Webui Main / Open Webui Main
8 files · 55 symbols · open-webui-main/src/
[Related: Routers]
[Related: Src / Open Webui Main / Open Webui Main]
[Related: Open Webui Main / Open Webui Main]
- lib/pyodide/pyodideSandboxHost.ts
  open-webui-main/src/lib/pyodide/pyodideSandboxHost.ts · 292 lines
  - PyodideSandboxHost
    > class · line 199
    - postMessage()
    - addEventListener()
    - removeEventListener()
    - terminate()
    - post()
  - post()
    > function · line 12
    - loadRuntime()
- lib/apis/apps/index.ts
  open-webui-main/src/lib/apis/apps/index.ts · 271 lines
  - getApps()
    > function · line 31
  - getAppById()
    > function · line 59
  - createNewApp()
    > function · line 87
  - updateAppById()
    > function · line 116
  - deleteAppById()
    > function · line 145
  - previewAppManifest()
    > function · line 173
  - connectAppById()
    > function · line 206
  - createAppInteraction()
    > function · line 239
- lib/apis/activity/index.ts
  open-webui-main/src/lib/apis/activity/index.ts · 84 lines
  - getActivity()
    > function · line 38
  - getWaitingChats()
    > function · line 71
- lib/i18n/settings-translations.ts
  open-webui-main/src/lib/i18n/settings-translations.ts · 20 lines
  - assembleSettingsTranslations()
    > Only semantic settings keys get this fallback; other translations keep their existing behavior. */
- lib/apis/artifacts/index.ts
  open-webui-main/src/lib/apis/artifacts/index.ts · 210 lines
  - request()
    > Throws the server's `detail`, as the other API clients do, so callers can toast it.
  - searchArtifacts()
    > function · line 86
  - getArtifactOwners()
    > function · line 95
  - createArtifact()
    > function · line 98
  - getArtifactById()
    > function · line 103
  - updateArtifactTitle()
    > function · line 109
  - updateArtifactAccessGrants()
    > function · line 120
  - updateArtifactFolderId()
    > function · line 129
  - deleteArtifactById()
    > function · line 132
  - viewArtifact()
    > function · line 135
  - getArtifactPreviewUrl()
    > function · line 142
  - updateArtifactPreview()
    > function · line 147
  - … (+7 more)
- lib/apis/audio/index.ts
  open-webui-main/src/lib/apis/audio/index.ts · 209 lines
  - getAudioConfig()
    > function · line 3
  - updateAudioConfig()
    > function · line 49
  - transcribeAudio()
    > function · line 79
  - synthesizeOpenAISpeech()
    > function · line 112
  - getModels()
    > function · line 154
  - getVoices()
    > function · line 182
- lib/i18n/index.ts
  open-webui-main/src/lib/i18n/index.ts · 174 lines
  - loadBundledResource()
    > function · line 20
  - loadResource()
    > function · line 23
  - updateI18n()
    > function · line 36
  - applyDirection()
    > RTL languages follow the language unless a direction is saved with the locale.
  - createI18nStore()
    > function · line 60
  - createIsLoadingStore()
    > function · line 86
  - toBundleCode()
    > function · line 105
  - initI18n()
    > function · line 123
  - getLanguages()
    > function · line 158
  - changeLanguage()
    > function · line 161
- lib/pyodide/createPyodideWorker.ts
  open-webui-main/src/lib/pyodide/createPyodideWorker.ts · 11 lines
  - createPyodideWorker()
    > function · line 7

## Open Webui Main / Open Webui Main
8 files · 144 symbols · open-webui-main/src/
[Related: Routers]
[Related: Src / Lib / Open Webui Main / Utils]
[Related: Src / Open Webui Main / Open Webui Main]
- lib/apis/channels/index.ts
  open-webui-main/src/lib/apis/channels/index.ts · 1080 lines
  - createNewChannel()
    > function · line 15
  - getChannels()
    > function · line 47
  - getChannelById()
    > function · line 78
  - getDMChannelByUserId()
    > function · line 109
  - getChannelMembersById()
    > function · line 140
  - updateChannelMemberActiveStatusById()
    > function · line 202
  - updateChannelMemberMuteStatusById()
    > function · line 238
  - addMembersById()
    > function · line 261
  - removeMembersById()
    > function · line 302
  - updateChannelById()
    > function · line 338
  - deleteChannelById()
    > function · line 374
  - getChannelMessages()
    > function · line 405
  - … (+18 more)
- lib/apis/configs/index.ts
  open-webui-main/src/lib/apis/configs/index.ts · 738 lines
  - setInterfaceVisibility()
    > function · line 5
  - importConfig()
    > function · line 21
  - exportConfig()
    > function · line 51
  - getConnectionsConfig()
    > function · line 78
  - getConnectionsCatalog()
    > function · line 105
  - getConnectorsCatalog()
    > function · line 132
  - getConnectorAuth()
    > function · line 159
  - setConnectionsConfig()
    > function · line 187
  - getToolServerConnections()
    > function · line 217
  - setToolServerConnections()
    > function · line 244
  - getMachineConnections()
    > function · line 274
  - setMachineConnections()
    > function · line 301
  - … (+17 more)
- lib/apis/calendar/index.ts
  open-webui-main/src/lib/apis/calendar/index.ts · 764 lines
  - getCalendars()
    > function · line 77
  - createCalendar()
    > function · line 105
  - updateCalendar()
    > function · line 134
  - deleteCalendar()
    > function · line 167
  - setDefaultCalendar()
    > function · line 195
  - getCalendarEvents()
    > function · line 228
  - createCalendarEvent()
    > function · line 268
  - getCalendarEventById()
    > function · line 300
  - updateCalendarEvent()
    > function · line 331
  - deleteCalendarEvent()
    > function · line 364
  - rsvpCalendarEvent()
    > function · line 392
  - searchCalendarEvents()
    > function · line 425
  - … (+10 more)
- lib/apis/automations/index.ts
  open-webui-main/src/lib/apis/automations/index.ts · 555 lines
  - startsNew()
    > Whether each run starts a new chat (or channel thread); targets saved before the option existed do. */
  - repliesInThread()
    > Whether a channel run's reply goes in a thread; targets saved before the option existed do. */
  - getRunVariables()
    > The prompt's input variables a manual run asks for. */
  - getAutomationHookUrl()
    > function · line 89
  - updateAutomationAccessGrants()
    > function · line 151
  - getAutomationModels()
    > function · line 169
  - getAutomationItems()
    > function · line 185
  - getAutomationOwners()
    > function · line 240
  - createAutomation()
    > function · line 268
  - getAutomationById()
    > function · line 297
  - updateAutomationById()
    > function · line 325
  - toggleAutomationById()
    > function · line 354
  - … (+6 more)
- lib/apis/files/index.ts
  open-webui-main/src/lib/apis/files/index.ts · 480 lines
  - FileContentError
    > class · line 426
  - uploadFile()
    > function · line 5
  - finish()
    > function · line 57
  - onStatus()
    > function · line 64
  - checkStatus()
    > Status may have landed before the listener was attached or while the socket was down.
  - getFileProcessStatus()
    > Null when the server could not be reached or could not answer, so the status is unknown. */
  - uploadDir()
    > function · line 131
  - getFiles()
    > function · line 157
  - searchFilesByPath()
    > function · line 191
  - searchFiles()
    > function · line 215
  - searchUserFiles()
    > function · line 223
  - getFileCountByPath()
    > function · line 231
  - … (+10 more)
- lib/apis/evaluations/index.ts
  open-webui-main/src/lib/apis/evaluations/index.ts · 304 lines
  - getLeaderboard()
    > function · line 3
  - getModelHistory()
    > function · line 37
  - getFeedbackModelIds()
    > function · line 71
  - getFeedbackItems()
    > function · line 99
  - exportAllFeedbacks()
    > function · line 147
  - createNewFeedback()
    > function · line 184
  - getFeedbackById()
    > function · line 215
  - updateFeedbackById()
    > function · line 246
  - deleteFeedbackById()
    > function · line 277
- lib/apis/canvases/index.ts
  open-webui-main/src/lib/apis/canvases/index.ts · 198 lines
  - request()
    > Throws the server's `detail`, as the other API clients do, so callers can toast it.
  - searchCanvases()
    > function · line 164
  - getCanvasOwners()
    > function · line 173
  - createCanvas()
    > function · line 176
  - getCanvasById()
    > function · line 179
  - getCanvasRefs()
    > function · line 181
  - updateCanvasTitle()
    > function · line 184
  - updateCanvasAccessGrants()
    > function · line 187
  - updateCanvasFolderId()
    > function · line 193
  - deleteCanvasById()
    > function · line 196
- lib/apis/comments/index.ts
  open-webui-main/src/lib/apis/comments/index.ts · 94 lines
  - CommentError
    > class · line 53
  - commentsRequest()
    > function · line 61
  - resourceQuery()
    > function · line 85
  - getComments()
    > function · line 90

## Src / Open Webui Main / Open Webui Main
4 files · 55 symbols · open-webui-main/src/lib/
[Related: Routers]
- apis/folders/index.ts
  open-webui-main/src/lib/apis/folders/index.ts · 581 lines
  - createNewFolder()
    > function · line 10
  - getActiveFolders()
    > function · line 51
  - getFolders()
    > function · line 62
  - getFolderById()
    > function · line 93
  - updateFolderById()
    > function · line 127
  - updateFolderIsExpandedById()
    > function · line 159
  - updateFolderParentIdById()
    > function · line 197
  - deleteFolderById()
    > function · line 235
  - markFolderChatsReadById()
    > function · line 269
  - updateFolderAccessById()
    > function · line 297
  - getSharedFolderChats()
    > function · line 335
  - getFolderUsers()
    > function · line 395
  - … (+4 more)
- apis/functions/index.ts
  open-webui-main/src/lib/apis/functions/index.ts · 622 lines
  - createNewFunction()
    > function · line 3
  - getFunctions()
    > function · line 34
  - getFunctionList()
    > function · line 65
  - loadFunctionByUrl()
    > function · line 96
  - exportFunctions()
    > function · line 130
  - getFunctionById()
    > function · line 161
  - updateFunctionById()
    > function · line 193
  - deleteFunctionById()
    > function · line 228
  - toggleFunctionById()
    > function · line 260
  - toggleGlobalById()
    > function · line 292
  - getFunctionValvesById()
    > function · line 324
  - getFunctionValvesSpecById()
    > function · line 356
  - … (+10 more)
- apis/groups/index.ts
  open-webui-main/src/lib/apis/groups/index.ts · 313 lines
  - createNewGroup()
    > function · line 3
  - getGroups()
    > function · line 34
  - getGroupById()
    > function · line 70
  - getGroupInfoById()
    > function · line 102
  - updateGroupById()
    > function · line 134
  - deleteGroupById()
    > function · line 169
  - addUserToGroup()
    > function · line 201
  - removeUserFromGroup()
    > function · line 236
  - getGroupPreview()
    > function · line 271
  - getGroupMembers()
    > function · line 299
- apis/images/index.ts
  open-webui-main/src/lib/apis/images/index.ts · 257 lines
  - getConfig()
    > function · line 3
  - updateConfig()
    > function · line 35
  - verifyImageConnection()
    > function · line 70
  - getImageConnectionModels()
    > function · line 103
  - getImageModels()
    > function · line 135
  - imageGenerations()
    > function · line 167
  - imageEdits()
    > function · line 206

## Src / Open Webui Main / Open Webui Main
4 files · 86 symbols · open-webui-main/src/lib/
[Related: Routers]
[Related: Src / Lib / Open Webui Main / Utils]
- apis/notes/index.ts
  open-webui-main/src/lib/apis/notes/index.ts · 789 lines
  - updateNotePages()
    > function · line 33
  - createNewNote()
    > function · line 47
  - getNotes()
    > function · line 78
  - searchNotes()
    > function · line 130
  - getNoteList()
    > function · line 208
  - getNoteById()
    > function · line 244
  - getNoteChatById()
    > function · line 276
  - getNoteChatsById()
    > function · line 312
  - createNoteChatById()
    > function · line 340
  - updateNoteById()
    > function · line 368
  - updateNoteAccessGrants()
    > function · line 408
  - deleteNoteById()
    > function · line 437
  - … (+13 more)
- apis/knowledge/index.ts
  open-webui-main/src/lib/apis/knowledge/index.ts · 1224 lines
  - validateKnowledgeUpload()
    > function · line 8
  - createNewKnowledge()
    > function · line 27
  - getExternalKnowledgeConnections()
    > function · line 67
  - createExternalKnowledgeConnection()
    > function · line 95
  - updateExternalKnowledgeConnection()
    > function · line 124
  - deleteExternalKnowledgeConnection()
    > function · line 157
  - testExternalKnowledgeConnection()
    > function · line 185
  - testExternalKnowledgeRetrieval()
    > function · line 213
  - testExternalKnowledgeSource()
    > function · line 249
  - listExternalKnowledgeStores()
    > function · line 278
  - createExternalKnowledgeSource()
    > function · line 307
  - updateExternalKnowledgeSource()
    > function · line 336
  - … (+24 more)
- apis/models/index.ts
  open-webui-main/src/lib/apis/models/index.ts · 576 lines
  - exportModels()
    > function · line 3
  - getModelItems()
    > function · line 14
  - getModelTags()
    > function · line 81
  - getModelOwners()
    > function · line 112
  - getBaseModelTags()
    > function · line 140
  - importModels()
    > function · line 171
  - getAllModels()
    > function · line 199
  - getBaseModels()
    > function · line 211
  - createNewModel()
    > function · line 247
  - getModelById()
    > function · line 289
  - toggleModelById()
    > function · line 324
  - updateModelById()
    > function · line 359
  - … (+7 more)
- apis/memories/index.ts
  open-webui-main/src/lib/apis/memories/index.ts · 206 lines
  - getMemories()
    > function · line 3
  - addNewMemory()
    > function · line 36
  - updateMemoryById()
    > function · line 76
  - queryMemory()
    > function · line 112
  - deleteMemoryById()
    > function · line 143
  - deleteMemoriesByUserId()
    > function · line 175

## Src / Open Webui Main / Open Webui Main
4 files · 51 symbols · open-webui-main/src/lib/
[Related: Routers]
- apis/openai/index.ts
  open-webui-main/src/lib/apis/openai/index.ts · 439 lines
  - getErrorMessage()
    > function · line 3
  - getOpenAIConfig()
    > function · line 22
  - updateOpenAIConfig()
    > function · line 57
  - getOpenAIModels()
    > function · line 88
  - getProviderModelCatalog()
    > function · line 118
  - downloadProviderModel()
    > function · line 145
  - getProviderModelDownloadStatus()
    > function · line 179
  - loadProviderModel()
    > function · line 215
  - unloadProviderModel()
    > function · line 243
  - deleteProviderModel()
    > function · line 276
  - verifyOpenAIConnection()
    > function · line 306
  - chatCompletion()
    > function · line 347
  - … (+2 more)
- apis/pins/index.ts
  open-webui-main/src/lib/apis/pins/index.ts · 99 lines
  - getPins()
    > What the user pinned and can still open, oldest first. Pinned chats come with the chats.
  - pinResource()
    > function · line 43
  - unpinResource()
    > function · line 72
- apis/prompts/index.ts
  open-webui-main/src/lib/apis/prompts/index.ts · 631 lines
  - createNewPrompt()
    > function · line 50
  - getPrompts()
    > function · line 82
  - getPromptTags()
    > function · line 113
  - getPromptOwners()
    > function · line 141
  - getPromptItems()
    > function · line 169
  - getPromptList()
    > function · line 236
  - getPromptById()
    > function · line 267
  - updatePromptById()
    > function · line 299
  - updatePromptMetadata()
    > function · line 335
  - setProductionPromptVersion()
    > function · line 370
  - togglePromptById()
    > function · line 405
  - deletePromptById()
    > function · line 433
  - … (+5 more)
- apis/ollama/index.ts
  open-webui-main/src/lib/apis/ollama/index.ts · 535 lines
  - verifyOllamaConnection()
    > function · line 3
  - getOllamaConfig()
    > function · line 33
  - updateOllamaConfig()
    > function · line 71
  - getOllamaUrls()
    > function · line 106
  - getOllamaVersion()
    > function · line 138
  - getOllamaModels()
    > function · line 170
  - generatePrompt()
    > function · line 206
  - generateEmbeddings()
    > function · line 245
  - generateTextCompletion()
    > function · line 271
  - generateChatCompletion()
    > function · line 298
  - unloadModel()
    > function · line 323
  - createModel()
    > function · line 348
  - … (+5 more)

## Src / Open Webui Main / Open Webui Main
4 files · 61 symbols · open-webui-main/src/lib/
[Related: Routers]
- apis/retrieval/index.ts
  open-webui-main/src/lib/apis/retrieval/index.ts · 724 lines
  - getRAGConfig()
    > function · line 3
  - updateRAGConfig()
    > function · line 67
  - getQuerySettings()
    > function · line 97
  - updateQuerySettings()
    > function · line 130
  - getEmbeddingConfig()
    > function · line 160
  - updateEmbeddingConfig()
    > function · line 213
  - getRerankingConfig()
    > function · line 243
  - updateRerankingConfig()
    > function · line 274
  - processYoutubeVideo()
    > function · line 310
  - processUrl()
    > function · line 341
  - processWeb()
    > function · line 383
  - processWebSearch()
    > function · line 426
  - … (+9 more)
- apis/skills/index.ts
  open-webui-main/src/lib/apis/skills/index.ts · 476 lines
  - createNewSkill()
    > function · line 3
  - getSkills()
    > function · line 34
  - getSkillList()
    > function · line 68
  - getSkillItems()
    > function · line 99
  - getSkillOwners()
    > function · line 151
  - exportSkills()
    > function · line 179
  - getSkillById()
    > function · line 210
  - updateSkillById()
    > function · line 241
  - updateSkillAccessGrants()
    > function · line 273
  - toggleSkillById()
    > function · line 304
  - deleteSkillById()
    > function · line 335
  - skillRequest()
    > function · line 376
  - … (+12 more)
- apis/runtimes/index.ts
  open-webui-main/src/lib/apis/runtimes/index.ts · 149 lines
  - getRuntimes()
    > function · line 64
  - probeRuntimes()
    > function · line 66
  - installRuntime()
    > function · line 69
  - restartRuntime()
    > function · line 74
  - setRuntimeEnabled()
    > function · line 77
  - updateRuntime()
    > function · line 80
  - streamRuntimeLogs()
    > function · line 83
  - removeRuntime()
    > function · line 108
  - searchHuggingFace()
    > function · line 119
  - getHuggingFaceVariants()
    > function · line 125
  - getRuntimeModels()
    > function · line 128
  - getRuntimeModelInfo()
    > function · line 138
  - … (+3 more)
- apis/search/index.ts
  open-webui-main/src/lib/apis/search/index.ts · 37 lines
  - searchWorkspace()
    > function · line 24

## Src / Open Webui Main / Open Webui Main
4 files · 58 symbols · open-webui-main/src/lib/
[Related: Routers]
- apis/tools/index.ts
  open-webui-main/src/lib/apis/tools/index.ts · 605 lines
  - toggleToolById()
    > function · line 3
  - createNewTool()
    > function · line 15
  - loadToolByUrl()
    > function · line 46
  - getTools()
    > function · line 80
  - getToolSpecs()
    > function · line 114
  - getToolList()
    > function · line 124
  - exportTools()
    > function · line 155
  - getToolById()
    > function · line 186
  - updateToolById()
    > function · line 218
  - updateToolAccessGrants()
    > function · line 254
  - deleteToolById()
    > function · line 283
  - getToolValvesById()
    > function · line 315
  - … (+10 more)
- apis/tasks/index.ts
  open-webui-main/src/lib/apis/tasks/index.ts · 188 lines
  - request()
    > Throws the server's `detail`, as the other API clients do, so callers can toast it.
  - getTasks()
    > function · line 133
  - getTaskAssignees()
    > function · line 143
  - countFolderTasks()
    > Tasks in a folder and its subfolders; they're deleted with the folder.
  - createTask()
    > function · line 150
  - getTaskTags()
    > Tags on the tasks the user can read, or one folder's, with how many tasks carry each.
  - getTaskTagsById()
    > function · line 162
  - addTaskTagById()
    > function · line 165
  - deleteTaskTagById()
    > function · line 168
  - updateTaskTagColorById()
    > function · line 171
  - getTaskById()
    > function · line 174
  - updateTaskById()
    > Only the fields given change; null clears one.
  - … (+3 more)
- apis/teams/index.ts
  open-webui-main/src/lib/apis/teams/index.ts · 152 lines
  - request()
    > Throws the server's `detail`, as the other API clients do, so callers can toast it.
  - getTeams()
    > Your active teams, or only your archived ones.
  - getAllTeams()
    > Every team, archived ones too, for the admin Teams page.
  - getJoinableTeams()
    > Teams the user can see but isn't in, to browse and join.
  - joinTeamById()
    > function · line 89
  - createNewTeam()
    > function · line 92
  - getTeamById()
    > function · line 106
  - getTeamInfoById()
    > function · line 108
  - getTeamMembers()
    > function · line 111
  - getTeamItems()
    > function · line 117
  - updateTeamById()
    > function · line 120
  - addTeamMembers()
    > function · line 135
  - … (+5 more)
- apis/streaming/index.ts
  open-webui-main/src/lib/apis/streaming/index.ts · 143 lines
  - createOpenAITextStream()
    > createOpenAITextStream takes a responseBody with a SSE response,
  - openAIStreamToIterator()
    > function · line 43
  - streamLargeDeltasAsRandomChunks()
    > streamLargeDeltasAsRandomChunks will chunk large deltas (length > 5) into random sized chunks between 1-3 characters
  - sleep()
    > function · line 142

## Src / Open Webui Main / Open Webui Main
4 files · 46 symbols · open-webui-main/src/lib/
[Related: Src / Lib / Open Webui Main / Utils]
[Related: Routers]
[Related: Src / Open Webui Main / Open Webui Main]
- apis/users/index.ts
  open-webui-main/src/lib/apis/users/index.ts · 863 lines
  - getUserGroups()
    > function · line 5
  - getUserDefaultPermissions()
    > function · line 32
  - updateUserDefaultPermissions()
    > function · line 59
  - getUserDefaultPermissionsDefaults()
    > function · line 89
  - updateUserRole()
    > function · line 116
  - getUsers()
    > function · line 147
  - searchUsers()
    > function · line 216
  - getAllUsers()
    > function · line 269
  - getUserSettings()
    > function · line 297
  - updateUserSettings()
    > function · line 323
  - getUserInfoById()
    > function · line 353
  - updateUserBanner()
    > Sets the session user's profile banner, or removes it when no image is given.
  - … (+17 more)
- components/comments/anchors.ts
  open-webui-main/src/lib/components/comments/anchors.ts · 225 lines
  - contentHash()
    > function · line 16
  - middleTruncate()
    > Display-only: flattens line breaks and keeps both ends of a long selection visible,
  - noteCommentText()
    > function · line 26
    - text()
  - getCommentSurfaces()
    > function · line 38
  - surfaceChanged()
    > function · line 40
  - commentSurface()
    > function · line 48
    - update()
  - surfaceText()
    > Both capture and lookup use the same visible text nodes, excluding interactive/hidden output.
  - anchorPosition()
    > function · line 96
    - matches()
  - selectedComment()
    > function · line 123
  - anchorRange()
    > function · line 177
  - highlightAnchor()
    > function · line 196
- apis/utils/index.ts
  open-webui-main/src/lib/apis/utils/index.ts · 99 lines
  - getGravatarUrl()
    > function · line 3
  - executeCode()
    > function · line 30
  - downloadDatabase()
    > function · line 64
- components/auth/styles.ts
  open-webui-main/src/lib/components/auth/styles.ts · 10 lines

## Src / Open Webui Main / Open Webui Main
5 files · 27 symbols · open-webui-main/src/lib/
[Related: Routers]
[Related: Components]
[Related: Src / Open Webui Main / Open Webui Main]
- workers/pyodide.worker.ts
  open-webui-main/src/lib/workers/pyodide.worker.ts · 363 lines
  - loadPyodideAndPackages()
    > function · line 20
  - ensurePyodide()
    > Ensure Pyodide is loaded. On the first call, loads and installs packages.
  - persistFS()
    > Persist the in-memory FS to IndexedDB (fire-and-forget with logging).
  - fsUploadFiles()
    > function · line 107
  - fsList()
    > function · line 119
  - fsRead()
    > function · line 142
  - fsDelete()
    > function · line 147
  - fsMkdir()
    > function · line 165
  - executeCode()
    > function · line 171
  - processResult()
    > function · line 318
- utils/characters/index.ts
  open-webui-main/src/lib/utils/characters/index.ts · 198 lines
  - parseFile()
    > function · line 3
  - parseJsonFile()
    > function · line 13
  - parsePngFile()
    > function · line 27
  - parsePngText()
    > function · line 44
  - readPngChunks()
    > function · line 64
  - decodeTextChunk()
    > function · line 102
  - extractCharacter()
    > function · line 118
    - getTrimmedValue()
  - detectFormats()
    > function · line 157
- workers/KokoroWorker.ts
  open-webui-main/src/lib/workers/KokoroWorker.ts · 107 lines
  - KokoroWorker
    > class · line 3
    - init()
    - generate()
    - processNextRequest()
    - terminate()
- workers/kokoro.worker.ts
  open-webui-main/src/lib/workers/kokoro.worker.ts · 59 lines
- utils/transitions/index.ts
  open-webui-main/src/lib/utils/transitions/index.ts · 49 lines
  - flyAndScale()
    > function · line 12
    - scaleConversion()
    - styleToString()

## Src / Open Webui Main / Open Webui Main
6 files · 71 symbols · open-webui-main/src/lib/
[Related: Src / Lib / Open Webui Main / Utils]
[Related: Routers]
- components/canvas/elements.ts
  open-webui-main/src/lib/components/canvas/elements.ts · 733 lines
  - colorValue()
    > A preset or hex color as hex; undefined for no color, or for anything a client made up.
  - colorOf()
    > Each person keeps one of the canvas colors, picked from their id.
  - newId()
    > function · line 78
  - placedSize()
    > A new sticky or shape's smallest size (min-w-24 min-h-24 and min-w-16 min-h-9 in CanvasShapeNode),
  - focusWhenVisible()
    > The flow keeps a new node invisible until it has measured it, and an invisible field can't take focus:
  - isInk()
    > function · line 112
  - isBox()
    > Nodes that stand on their own place: arrows go around them, and the layout places them.
  - center()
    > function · line 117
  - crosses()
    > Does the straight line from a to b pass through this box?
  - facingSides()
    > Without a side, an arrow leaves and enters on the sides facing each other. If another box stands in the
  - toFlowNode()
    > `laysOut`: this screen will place nodes waiting for a place, so it keeps them out of sight until it has.
  - toFlowEdge()
    > function · line 224
    - marker()
  - … (+24 more)
- apis/analytics/index.ts
  open-webui-main/src/lib/apis/analytics/index.ts · 332 lines
  - getModelAnalytics()
    > function · line 3
  - getUserAnalytics()
    > function · line 41
  - getMessages()
    > function · line 83
  - getSummary()
    > function · line 129
  - getDailyStats()
    > function · line 167
  - getTokenUsage()
    > function · line 211
  - getModelChats()
    > function · line 249
  - getModelOverview()
    > function · line 299
- apis/analytics/sessions.ts
  open-webui-main/src/lib/apis/analytics/sessions.ts · 202 lines
  - request()
    > function · line 91
  - getSessions()
    > function · line 112
  - getSessionMessages()
    > function · line 129
  - getSessionEvents()
    > function · line 143
  - getSessionTrace()
    > function · line 186
- components/canvas/session.ts
  open-webui-main/src/lib/components/canvas/session.ts · 180 lines
  - CanvasSession
    > One canvas's live document over the same socket events notes use (ydoc:document:*).
    - join()
    - markSynced()
    - seed()
    - snapshot()
    - moveCursor()
    - sendCursor()
      > One at a time: the server's answer sends the latest place, so a slow connection skips the ones between.
    - send()
    - destroy()
  - isEmptyState()
    > function · line 12
- apis/videos/index.ts
  open-webui-main/src/lib/apis/videos/index.ts · 166 lines
  - getConfig()
    > function · line 3
  - updateConfig()
    > function · line 35
  - verifyVideoConnection()
    > function · line 70
  - getVideoConnectionModels()
    > function · line 103
  - getVideoModels()
    > function · line 135
- components/tasks/groups.ts
  open-webui-main/src/lib/components/tasks/groups.ts · 153 lines
  - groupTasks()
    > function · line 52
  - statusForCategory()
    > The status a task takes when moved into a category: its folder's first status with that glyph. */

## Src / Open Webui Main / Open Webui Main
10 files · 97 symbols · open-webui-main/src/lib/
[Related: Src / Lib / Open Webui Main / Utils]
[Related: Src / Open Webui Main / Open Webui Main]
[Related: Routers]
- apis/chats/index.ts
  open-webui-main/src/lib/apis/chats/index.ts · 1865 lines
  - getErrorDetail()
    > function · line 4
  - getChatConfig()
    > function · line 12
  - updateChatConfig()
    > function · line 40
  - createNewChat()
    > function · line 69
  - unarchiveAllChats()
    > function · line 110
  - unshareAllChats()
    > function · line 142
  - importChats()
    > function · line 174
  - getChatList()
    > function · line 205
  - getChatListByUserId()
    > function · line 279
  - getArchivedChatList()
    > function · line 333
  - getArchivedChatCount()
    > function · line 387
  - getSharedChatList()
    > function · line 415
  - … (+42 more)
- components/notes/links.ts
  open-webui-main/src/lib/components/notes/links.ts · 149 lines
  - noteHref()
    > function · line 15
  - parseNoteHref()
    > The target of a note URL, relative or on this site; null for any other link. */
  - pageTitle()
    > function · line 38
  - findBlock()
    > Walks editor JSON for the block with this id. */
  - blockText()
    > function · line 56
  - pageBlocks()
    > Headings and other linkable blocks of a page, for picking a block to link to. */
  - createNoteDirectory()
    > Notes that links point at, loaded once and kept current, so a link always shows the
    - bump()
    - load()
    - get()
      > The note, if loaded; undefined while loading, null when missing or not readable. */
    - title()
      > Display title, or null when the target is gone; undefined while it loads. */
- components/workspace/common/versionDiff.ts
  open-webui-main/src/lib/components/workspace/common/versionDiff.ts · 49 lines
  - versionDiffHunks()
    > function · line 7
    - flush()
- apis/chats/view.ts
  open-webui-main/src/lib/apis/chats/view.ts · 37 lines
  - ChatViewConflict
    > class · line 7
  - request()
    > function · line 13
  - getChatView()
    > function · line 30
  - updateChatView()
    > function · line 31
- components/notes/utils.ts
  open-webui-main/src/lib/components/notes/utils.ts · 333 lines
  - downloadNote()
    > function · line 14
    - pages()
  - downloadPdf()
    > function · line 64
  - groupNotes()
    > Notes by when they were updated, as (time range, notes) in the list's order.
  - setNoteDragData()
    > Same payload as sidebar page links, so a note can be dropped into split view;
  - createNoteHandler()
    > function · line 160
  - tabRows()
    > function · line 192
  - tabAncestors()
    > function · line 237
  - tabBranchIds()
    > function · line 248
  - siblingMove()
    > function · line 267
  - pageDropMove()
    > function · line 291
  - contentFiles()
    > function · line 321
- components/notes/markdown.ts
  open-webui-main/src/lib/components/notes/markdown.ts · 92 lines
  - escape()
    > function · line 7
  - noteMarkdownToHtml()
    > function · line 90
- apis/notifications/index.ts
  open-webui-main/src/lib/apis/notifications/index.ts · 82 lines
  - jsonRequest()
    > function · line 24
  - getNotificationEvents()
    > function · line 53
  - getNotificationTargets()
    > function · line 58
  - createNotificationTarget()
    > function · line 63
  - updateNotificationTarget()
    > function · line 68
  - deleteNotificationTarget()
    > function · line 74
  - setDefaultNotificationTarget()
    > function · line 77
  - testNotificationTarget()
    > function · line 80
- apis/notifications/inbox.ts
  open-webui-main/src/lib/apis/notifications/inbox.ts · 74 lines
  - inboxRequest()
    > function · line 38
- components/workspace/Knowledge/KnowledgeBase/types.ts
  open-webui-main/src/lib/components/workspace/Knowledge/KnowledgeBase/types.ts · 42 lines
  - fileName()
    > function · line 34
  - newViewerState()
    > function · line 36
- components/notes/extensions.ts
  open-webui-main/src/lib/components/notes/extensions.ts · 40 lines
  - getNoteContentExtensions()
    > The blocks and marks only notes have. Every editor of a note needs all of them, with RichTextInput's link, image and

## Src / Open Webui Main / Open Webui Main
19 files · 211 symbols · open-webui-main/src/lib/
[Related: Src / Lib / Open Webui Main / Utils]
[Related: Src / Open Webui Main / Open Webui Main]
[Related: Routers]
- stores/session.ts
  open-webui-main/src/lib/stores/session.ts · 210 lines
  - getAccessToken()
    > function · line 18
  - hasSession()
    > function · line 19
  - sessionRevision()
    > function · line 20
  - expiresSoon()
    > function · line 21
  - remember()
    > function · line 23
  - setBrowserSession()
    > function · line 34
  - setNativeSession()
    > function · line 41
  - clearAccessToken()
    > function · line 47
  - notifySignIn()
    > function · line 55
  - watchSession()
    > function · line 59
  - watchBrowserActivity()
    > function · line 79
    - report()
  - sleep()
    > function · line 113
  - … (+5 more)
- apis/machines/index.ts
  open-webui-main/src/lib/apis/machines/index.ts · 1090 lines
  - MachineRequestError
    > class · line 225
  - filesystemFile()
    > function · line 18
  - getMachineFeatures()
    > Missing flags mean unsupported; never probe a new endpoint on an older server.
    - load()
  - resolveMachineTarget()
    > function · line 197
  - machineHeaders()
    > function · line 263
  - joinMachinePath()
    > function · line 275
  - basename()
    > function · line 281
  - hasHiddenPathPart()
    > function · line 284
  - getMachines()
    > function · line 302
  - checkMachineAccess()
    > The given users and groups that cannot use a machine. */
  - getCwd()
    > function · line 333
  - listFiles()
    > function · line 348
  - … (+36 more)
- stores/folderStates.ts
  open-webui-main/src/lib/stores/folderStates.ts · 431 lines
  - notify()
    > function · line 75
  - resourceKey()
    > function · line 79
  - revision()
    > function · line 80
  - changed()
    > function · line 81
  - folderChatPageKey()
    > function · line 83
  - getFolderState()
    > function · line 102
  - isCancelledFolderRequest()
    > function · line 106
  - request()
    > Navigation changes readers, not the lifetime of their successfully loaded data.
  - loadFolderDetails()
    > function · line 149
  - updateFolderDetails()
    > function · line 166
  - loadFolderChatPage()
    > function · line 174
  - findFolderChat()
    > The folder a chat is known to be in, without asking the server. */
  - … (+11 more)
- stores/chatViewStates.ts
  open-webui-main/src/lib/stores/chatViewStates.ts · 383 lines
  - key()
    > Home (no chat yet) is one entry per user, kept in memory until a chat takes it over.
  - notify()
    > function · line 61
  - serializeChatView()
    > function · line 64
  - chatViewEntry()
    > function · line 99
  - loadChatView()
    > function · line 124
    - load()
  - changeChatView()
    > function · line 155
  - mergeSavedView()
    > Takes the tabs another window opened and closed; this window keeps its own arrangement. */
  - flushChatView()
    > function · line 187
  - updateViewTab()
    > function · line 227
  - renameChatTabs()
    > function · line 242
  - closeChatTabs()
    > function · line 253
  - createViewSession()
    > function · line 268
    - request()
  - … (+5 more)
- stores/chatList.ts
  open-webui-main/src/lib/stores/chatList.ts · 274 lines
  - refreshActivity()
    > function · line 47
  - setActivityView()
    > function · line 57
  - refreshActiveFolders()
    > function · line 71
  - setChatListView()
    > function · line 94
  - refreshChatList()
    > function · line 120
  - registerFolderRefreshHandler()
    > function · line 157
  - refreshFolderChatLists()
    > function · line 164
  - setChatTitle()
    > Folder lists and open tabs keep their own copy of a chat's title.
  - refreshSidebar()
    > function · line 181
  - loadNextChatListPage()
    > function · line 189
  - setChatActive()
    > function · line 224
    - updateChat()
  - setChatReadAt()
    > function · line 243
    - updateChat()
  - … (+2 more)
- apis/auths/reauth.ts
  open-webui-main/src/lib/apis/auths/reauth.ts · 72 lines
  - beginDeviceLogin()
    > function · line 13
  - confirmedPost()
    > Retry only a request the server explicitly rejected before performing the action.
    - send()
- stores/index.ts
  open-webui-main/src/lib/stores/index.ts · 721 lines
  - onSocketRestored()
    > Runs when a lost connection comes back, not when it is first made.
  - isHomeOwn()
    > function · line 215
  - fitsContent()
    > As tall as what they hold, such as a message being typed, so only their width can be set. */
  - unplaced()
    > function · line 221
  - withHomeWidget()
    > A new widget goes after the ones already there, ahead of Activity below them. */
  - homeBuiltinOf()
    > function · line 260
  - homeWidgetLabels()
    > Names of everything on Home but artifacts, which have their own, and the message box. */
- apis/machines/socket.ts
  open-webui-main/src/lib/apis/machines/socket.ts · 119 lines
  - assignTerminalChat()
    > function · line 3
    - finish()
    - onMessage()
    - onClose()
  - openMachineSocket()
    > function · line 38
  - readTerminalStream()
    > Streams use the same response bodies as their HTTP endpoints.
    - connect()
- apis/machines/sourceText.ts
  open-webui-main/src/lib/apis/machines/sourceText.ts · 67 lines
  - checkSourceSize()
    > function · line 3
  - readSourceResponse()
    > Read complete UTF-8 source, never a truncated preview or binary placeholder. */
    - cancel()
- stores/sessionBinding.ts
  open-webui-main/src/lib/stores/sessionBinding.ts · 63 lines
  - openKeys()
    > function · line 3
  - browserKey()
    > function · line 12
  - base64()
    > function · line 38
  - signBrowserChallenge()
    > function · line 42
- apis/machines/browser.ts
  open-webui-main/src/lib/apis/machines/browser.ts · 43 lines
  - getBrowserSession()
    > function · line 11
  - createBrowserSession()
    > function · line 14
  - updateBrowserSession()
    > function · line 21
  - closeBrowserSession()
    > function · line 35
  - browserViewUrl()
    > function · line 41
- apis/auths/index.ts
  open-webui-main/src/lib/apis/auths/index.ts · 645 lines
  - getAdminDetails()
    > function · line 10
  - getAdminConfig()
    > function · line 37
  - updateAdminConfig()
    > function · line 64
  - getSessionUser()
    > function · line 71
  - ldapUserSignIn()
    > function · line 99
  - getLdapConfig()
    > function · line 132
  - updateLdapConfig()
    > function · line 159
  - getLdapServer()
    > function · line 189
  - updateLdapServer()
    > function · line 216
  - getOAuthConfig()
    > function · line 244
  - updateOAuthConfig()
    > function · line 271
  - userSignIn()
    > function · line 299
  - … (+11 more)
- apis/machines/git.ts
  open-webui-main/src/lib/apis/machines/git.ts · 241 lines
  - gitRemoteWebUrl()
    > function · line 53
  - gitRequest()
    > function · line 69
  - gitAction()
    > function · line 105
  - normalizeGitUrl()
    > function · line 137
  - repositoryFolderName()
    > function · line 140
  - cloneRepository()
    > function · line 148
    - quote()
    - getGitAccount()
      > `host` is a host name or a clone URL; sign-ins belong to the machine, not a repository.
    - connectGitHost()
    - disconnectGitHost()
    - getGitIdentity()
    - setGitIdentity()
    - needsGitSignIn()
      > Git's own messages when a host wants a sign-in it doesn't have.
- apis/machines/recentFolders.ts
  open-webui-main/src/lib/apis/machines/recentFolders.ts · 78 lines
  - historyDirectory()
    > function · line 10
  - loadRecentFolders()
    > function · line 16
  - rememberRecentFolder()
    > function · line 59
- apis/machines/events.ts
  open-webui-main/src/lib/apis/machines/events.ts · 76 lines
  - watchMachineEvents()
    > function · line 4
    - connect()
  - watchMachineFiles()
    > function · line 46
  - watchMachinePorts()
    > function · line 62
- stores/pins.ts
  open-webui-main/src/lib/stores/pins.ts · 76 lines
  - refreshPins()
    > function · line 11
  - isPinned()
    > function · line 15
  - movePin()
    > Put a pinned item beside another one, or last. */
  - togglePin()
    > function · line 65
- stores/chatCache.ts
  open-webui-main/src/lib/stores/chatCache.ts · 42 lines
  - cacheChat()
    > function · line 11
  - requestChat()
    > function · line 24
  - getCachedChat()
    > function · line 31
- apis/auths/mfa.ts
  open-webui-main/src/lib/apis/auths/mfa.ts · 40 lines
  - mfaRequest()
    > function · line 10
- stores/inbox.ts
  open-webui-main/src/lib/stores/inbox.ts · 21 lines
  - setInboxCount()
    > function · line 7
  - refreshInboxCount()
    > function · line 12

## Components
30 files · 219 symbols · open-webui-main/src/lib/components/
[Related: Src / Lib / Open Webui Main / Utils]
[Related: Src / Open Webui Main / Open Webui Main]
[Related: Src / Open Webui Main / Open Webui Main]
- common/RichTextInput/Math.ts
  open-webui-main/src/lib/components/common/RichTextInput/Math.ts · 147 lines
  - loadKatex()
    > function · line 4
  - render()
    > function · line 24
  - edit()
    > function · line 33
  - commit()
    > function · line 40
- chat/Messages/agentViews.ts
  open-webui-main/src/lib/components/chat/Messages/agentViews.ts · 451 lines
  - obj()
    > function · line 27
  - list()
    > function · line 29
  - str()
    > function · line 30
  - exitCode()
    > function · line 31
  - header()
    > function · line 36
  - formatHunks()
    > `@@ -a,b +c,d @@` headers give a diff its line numbers. Unnumbered hunks keep a bare `@@`
  - patch()
    > Diffs two texts into hunks with 3 lines of context. Whole files are numbered from line 1;
  - isPatch()
    > function · line 67
  - isSnippetEdit()
    > Antigravity replaces bare snippets (one chunk, or a ReplacementChunks list), so its diffs
  - plain()
    > Tool results arrive as text, content blocks or result objects, depending on the agent.
    - codexFile()
    - editFile()
    - agentView()
    - parseObject()
    - lines()
    - pathOf()
    - terminalView()
      > Open WebUI's own Open Terminal tools and run_program, by name. Each finished result must have
    - fileName()
    - … (+3 more)
- chat/Messages/diff.ts
  open-webui-main/src/lib/components/chat/Messages/diff.ts · 144 lines
  - parseDiffRows()
    > function · line 11
  - emphasizePair()
    > function · line 84
  - reverseGitDiff()
    > Reverse a Git patch against the saved file, leaving the editor's unsaved buffer alone.
- chat/Messages/structuredOutput.ts
  open-webui-main/src/lib/components/chat/Messages/structuredOutput.ts · 1042 lines
  - getTextFromParts()
    > function · line 139
  - stringifyAttribute()
    > function · line 150
  - isDoneStatus()
    > function · line 164
  - getMessageText()
    > function · line 168
  - getReasoningText()
    > function · line 172
  - getToolResultText()
    > function · line 177
  - parseJSONStringValue()
    > function · line 189
  - isToolResultError()
    > function · line 205
  - getInlineFileFromToolOutput()
    > function · line 241
  - getResourceFromToolOutput()
    > The note, canvas or artifact a tool call created, changed or deleted. */
  - getToolMethod()
    > The method a manage_ tool was called with. */
    - buildToolCallToken()
    - buildReasoningToken()
    - buildCodeInterpreterToken()
    - getOpenAIToolSummary()
    - buildOpenAIToolToken()
    - buildDetailToken()
    - isHiddenToolCall()
    - buildOutputDisplayItems()
    - … (+13 more)
- chat/Tabs/tabs.ts
  open-webui-main/src/lib/components/chat/Tabs/tabs.ts · 364 lines
  - createTabsState()
    > function · line 84
  - normalizeChatTab()
    > Read layouts saved before all conversation tabs used kind: 'chat'. */
  - setMainChatTab()
    > function · line 116
  - setSplitTabs()
    > function · line 138
  - activateTab()
    > function · line 158
  - openTab()
    > function · line 173
  - openTabInSplit()
    > Opens `tab` in a group beside the one holding `besideId`, so both stay in view. */
  - removeLayoutGroup()
    > function · line 205
  - removeFromGroup()
    > function · line 212
  - removeTab()
    > function · line 241
  - moveTab()
    > function · line 246
  - moveTabToGroup()
    > function · line 259
  - … (+5 more)
- chat/Tabs/gitPanel.ts
  open-webui-main/src/lib/components/chat/Tabs/gitPanel.ts · 189 lines
  - relativeTime()
    > function · line 10
  - checkName()
    > function · line 36
  - checkLink()
    > function · line 37
  - checkResult()
    > function · line 38
  - checkOutcome()
    > function · line 42
  - checksSummary()
    > function · line 65
  - noteLocation()
    > Where a review comment was left. An outdated one has no line.
  - quote()
    > function · line 91
  - notes()
    > function · line 97
  - issuePrompt()
    > function · line 105
  - checkPrompt()
    > function · line 123
  - notePrompt()
    > function · line 139
  - … (+2 more)
- common/diffEditorAlignment.ts
  open-webui-main/src/lib/components/common/diffEditorAlignment.ts · 141 lines
  - RowSpacer
    > class · line 15
    - eq()
    - toDOM()
    - estimatedHeight()
  - alignmentGeometryChanged()
    > Font measurements can differ by fractions of a pixel between virtualized lines.
  - clearLineAlignment()
    > function · line 42
  - lineTextTop()
    > function · line 53
  - alignChangedLines()
    > Measure matching rows locally; estimate unmatched ranges so large insertions remain scrollable.
    - previous()
    - apply()
- common/RichTextInput/Collaboration.ts
  open-webui-main/src/lib/components/common/RichTextInput/Collaboration.ts · 642 lines
  - SocketIOCollaborationProvider
    > Collaborative editing for one editor. Editors showing the same document on
    - revealCursor()
    - revealPendingCursor()
    - getEditorExtension()
    - setEditor()
    - flush()
    - destroy()
  - DocumentSession
    > One Y.Doc and room membership per socket and document. The server tracks
    - primary()
      > Every editor renders the same Y.Doc, so any of them can supply the content.
    - editorReady()
    - release()
    - markSynced()
    - initializeContent()
    - sendContentSnapshot()
      > Send the merged content; the remote sender had not seen our edits yet.
    - join()
    - flush()
    - … (+2 more)
  - EditorAwareness
    > One editor's view of the shared awareness. y-prosemirror clears the cursor
    - clientID()
    - doc()
    - on()
    - off()
    - getStates()
    - getLocalState()
    - setLocalStateField()
  - SimpleAwareness
    > Simple awareness implementation
    - on()
    - off()
    - getLocalState()
    - getStates()
    - setLocalStateField()
    - applyUpdate()
    - encodeUpdate()
  - generateUserColor()
    > function · line 33
- common/RichTextInput/listDragHandlePlugin.js
  open-webui-main/src/lib/components/common/RichTextInput/listDragHandlePlugin.js · 579 lines
  - moveBlock()
    > @param {Pick<import('prosemirror-view').EditorView, 'state' | 'dispatch' | 'editable' | 'focus'>} view
  - listDragHandlePlugin()
    > function · line 31
    - cleanupDrag()
    - isListItem()
    - isListNode()
    - listTypeToItemTypeName()
    - getEnclosingListAt()
      > Find the nearest enclosing list container at/around a pos
    - normalizeItemForList()
    - buildHandleDecos()
      > Decorations
    - findListItemAround()
    - … (+13 more)
- common/diffEditor.ts
  open-webui-main/src/lib/components/common/diffEditor.ts · 454 lines
  - DiffEditorView
    > The existing row alignment owns spacing; MergeView's second spacer pass would fight it.
    - syncScroll()
    - dispatch()
    - destroy()
  - CollapsedLines
    > class · line 334
    - toDOM()
    - estimatedHeight()
    - ignoreEvent()
  - ChangedLineMarker
    > class · line 367
  - matchingLinePairs()
    > Pair unchanged rows and the rows whose text survives within changed chunks.
  - changedLinePairs()
    > Match rows by the text preserved inside a chunk, not their ordinal position.
  - changedLineCounts()
    > function · line 199
    - count()
  - chunkOverview()
    > function · line 219
    - range()
  - nearestOverviewChunk()
    > function · line 230
  - copyChunk()
    > function · line 247
  - keepBothChunk()
    > function · line 260
  - selectedChunk()
    > function · line 276
  - visibleDiffChunks()
    > function · line 284
  - … (+2 more)
- chat/Messages/builtinToolLabels.ts
  open-webui-main/src/lib/components/chat/Messages/builtinToolLabels.ts · 307 lines
  - labels()
    > function · line 13
  - toolCallLabel()
    > The label for a tool call: a fixed failure label for builtins, else the model's label,
- common/RichTextInput/AutoCompletion.js
  open-webui-main/src/lib/components/common/RichTextInput/AutoCompletion.js · 303 lines
  - getFollowUpSuggestion()
    > function · line 20
  - setFollowUpSuggestion()
    > function · line 29
  - acceptFollowUpSuggestion()
    > function · line 35
  - handleAICompletion()
    > function · line 95
- common/RichTextInput/NoteLink.ts
  open-webui-main/src/lib/components/common/RichTextInput/NoteLink.ts · 239 lines
  - targetFromElement()
    > function · line 25
  - render()
    > function · line 116
  - linkText()
    > function · line 179
- common/RichTextInput/Image/image.ts
  open-webui-main/src/lib/components/common/RichTextInput/Image/image.ts · 195 lines
- common/RichTextInput/FileAttachment.ts
  open-webui-main/src/lib/components/common/RichTextInput/FileAttachment.ts · 175 lines
  - create()
    > function · line 85
- common/RichTextInput/Callout.ts
  open-webui-main/src/lib/components/common/RichTextInput/Callout.ts · 166 lines
  - set()
    > function · line 82
  - props()
    > function · line 89
  - render()
    > function · line 115
- chat/FileNav/fileIcon.ts
  open-webui-main/src/lib/components/chat/FileNav/fileIcon.ts · 164 lines
  - fileIconName()
    > function · line 6
- common/RichTextInput/NoteEmbed.ts
  open-webui-main/src/lib/components/common/RichTextInput/NoteEmbed.ts · 142 lines
  - embeddedContent()
    > The JSON an embed shows: a whole page, a block, or a heading with its section. */
    - siblings()
  - render()
    > function · line 87
- common/RichTextInput/suggestions.ts
  open-webui-main/src/lib/components/common/RichTextInput/suggestions.ts · 136 lines
  - getSuggestionRenderer()
    > function · line 5
- common/RichTextInput/BlockId.ts
  open-webui-main/src/lib/components/common/RichTextInput/BlockId.ts · 69 lines
- common/RichTextInput/Hashtag.ts
  open-webui-main/src/lib/components/common/RichTextInput/Hashtag.ts · 69 lines
  - decorate()
    > function · line 10
- common/RichTextInput/Footnote.ts
  open-webui-main/src/lib/components/common/RichTextInput/Footnote.ts · 66 lines
- common/diffEditorHistory.ts
  open-webui-main/src/lib/components/common/diffEditorHistory.ts · 49 lines
  - DiffUndoHistory
    > Keep the panes' native undo groups in chronological order.
    - nextSide()
    - extension()
    - record()
- chat/threads.ts
  open-webui-main/src/lib/components/chat/threads.ts · 44 lines
  - createChatThreads()
    > A chat's subagents, background commands and timers, kept current while anything reads them. */
    - reload()
    - onEvent()
- chat/Messages/machinePaths.ts
  open-webui-main/src/lib/components/chat/Messages/machinePaths.ts · 41 lines
  - isMachinePath()
    > function · line 18
    - linkMachinePaths()
- chat/Placeholder/folderChat.ts
  open-webui-main/src/lib/components/chat/Placeholder/folderChat.ts · 40 lines
  - wantsBrowserTab()
    > function · line 8
  - markRead()
    > function · line 11
  - openFolderChat()
    > Opens a chat from the folder view in an internal tab beside it, the same way mention
- chat/FileNav/gitTreeStatus.ts
  open-webui-main/src/lib/components/chat/FileNav/gitTreeStatus.ts · 38 lines
  - gitTreePath()
    > function · line 3
  - gitTreeStatus()
    > function · line 20
- common/RichTextInput/commands.ts
  open-webui-main/src/lib/components/common/RichTextInput/commands.ts · 27 lines
- chat/context.ts
  open-webui-main/src/lib/components/chat/context.ts · 15 lines
  - setChatContext()
    > function · line 5
  - getChatContext()
    > The enclosing chat's state, or the main chat's stores outside any chat. */
- common/RichTextInput/Image/index.ts
  open-webui-main/src/lib/components/common/RichTextInput/Image/index.ts · 6 lines

## Src / Lib / Open Webui Main / Utils
56 files · 447 symbols · open-webui-main/src/lib/utils/
[Related: Routers]
[Related: Src / Open Webui Main / Open Webui Main]
[Related: Src / Lib / Open Webui Main / Utils]
- index.ts
  open-webui-main/src/lib/utils/index.ts · 2806 lines
  - resolveDefaultModelIds()
    > function · line 34
  - sleep()
    > function · line 46
  - formatNumber()
    > function · line 48
  - escapeRegExp()
    > function · line 54
  - replaceOutsideCode()
    > Replace tokens outside code blocks only
  - replaceTokens()
    > function · line 68
  - sanitizeResponseContent()
    > function · line 98
  - processResponseContent()
    > function · line 109
  - isChineseChar()
    > function · line 114
  - processChineseContent()
    > Tackle "Model output issue not following the standard Markdown/LaTeX format" in Chinese.
  - processChineseDelimiters()
    > Helper function for `processChineseContent`
  - unescapeHtml()
    > function · line 185
  - … (+75 more)
- machines.ts
  open-webui-main/src/lib/utils/machines.ts · 74 lines
  - selectMachine()
    > Select a chat's machine at once, saving it to the chat in the background.
  - machineIdOf()
    > A present current key wins, even when empty, so clearing a machine is not undone by a stale old key. */
  - metaMachineIdOf()
    > function · line 37
  - shortenHome()
    > The machine's own home isn't known to the page, so this shortens the usual ones to ~. */
  - isMachine()
    > function · line 44
  - modelNameFromId()
    > For a model missing from the list: agent ids (agent:<machine>:<provider>:<model>) read as provider/model, as discovery names them. */
  - isMachineRef()
    > function · line 50
  - machineEventName()
    > Machine events were sent as terminal:*. Returns the event name without either prefix. */
- chatId.ts
  open-webui-main/src/lib/utils/chatId.ts · 30 lines
  - createTemporaryChatId()
    > function · line 8
  - isTemporaryChatId()
    > function · line 13
  - isSavedChatId()
    > function · line 18
  - folderSessionId()
    > The session a person's panels in a folder run under, in place of a chat id. */
  - isFolderSessionId()
    > function · line 28
- pptxToHtml.ts
  open-webui-main/src/lib/utils/pptxToHtml.ts · 1264 lines
  - emuToPx()
    > function · line 13
  - parseEmu()
    > function · line 15
  - getTag()
    > function · line 71
  - normalizePath()
    > function · line 73
  - dirname()
    > function · line 83
  - basename()
    > function · line 84
  - resolveTarget()
    > function · line 86
  - readXml()
    > function · line 92
  - readRels()
    > function · line 99
  - readThemeColors()
    > function · line 122
  - getRelationshipTarget()
    > function · line 150
  - parseXfrm()
    > function · line 158
  - … (+38 more)
- folders.ts
  open-webui-main/src/lib/utils/folders.ts · 187 lines
  - customStatuses()
    > function · line 44
  - statusDefs()
    > "No status" first, then the folder's statuses in its own order (matches the server).
  - groupedStatusDefs()
    > Grouped views follow the folder's order; a `{ id: 'none' }` entry in meta.statuses places
  - priorityDefs()
    > Picker order.
  - priorityKey()
    > function · line 102
  - newStatusId()
    > function · line 107
  - statusKey()
    > function · line 144
  - hasDirectory()
    > Whether a folder, or one inside it, is on a directory. */
  - isChatUnread()
    > function · line 185
- ui-visibility.ts
  open-webui-main/src/lib/utils/ui-visibility.ts · 137 lines
  - isControlVisible()
    > function · line 135
- tags.ts
  open-webui-main/src/lib/utils/tags.ts · 60 lines
  - getTagName()
    > function · line 3
  - normalizeTags()
    > function · line 13
  - tagColor()
    > The tag's chosen color, or a stable default from its id. The palette lives only here.
  - colorDot()
    > function · line 58
  - tagDot()
    > function · line 59
- safeImageUrl.ts
  open-webui-main/src/lib/utils/safeImageUrl.ts · 41 lines
  - safeImageUrl()
    > Validates an image URL against an allowlist of safe patterns and returns
- pdf.ts
  open-webui-main/src/lib/utils/pdf.ts · 230 lines
  - saveElementPdf()
    > Draws one page at a time so no canvas exceeds the browser's size limit.
    - collectBlocks()
  - waitForRender()
    > Resolves once the element has not changed for a second, or after 10 seconds.
  - done()
    > function · line 149
  - saveChatPdf()
    > function · line 162
    - setStyle()
  - saveTextPdf()
    > function · line 187
- codeHighlight.ts
  open-webui-main/src/lib/utils/codeHighlight.ts · 203 lines
  - extToLang()
    > Resolve a file extension to a Shiki language id, or null if not supported.
  - languageForFilePath()
    > Resolve filenames as well as extensions (Dockerfile and Makefile have no extension). */
  - isCodeFile()
    > Returns true if the given file path has a code-file extension that Shiki can highlight.
  - highlightCode()
    > Highlight code using Shiki with dual light/dark themes via CSS variables.
  - highlightCodeBlock()
    > Highlight a Markdown fence, falling back to plain text for unknown language tags. */
- voice-avatar-animation.ts
  open-webui-main/src/lib/utils/voice-avatar-animation.ts · 196 lines
  - validateAnimation()
    > function · line 11
    - visit()
  - loadBodyAnimation()
    > function · line 162
- voice-avatar.ts
  open-webui-main/src/lib/utils/voice-avatar.ts · 159 lines
  - avatarAssetIds()
    > function · line 7
  - routeAvatarAnimation()
    > Reply synchronously even when the call panel has closed and has no listener.
  - readAvatar()
    > Validate before GLTFLoader can fetch resources or allocate GPU buffers.
  - validateAvatar()
    > function · line 134
- hash.ts
  open-webui-main/src/lib/utils/hash.ts · 132 lines
  - computeFileHash()
    > Compute SHA-256 checksum of a File.
  - hexEncode()
    > function · line 21
  - rotr()
    > function · line 43
  - sha256Fallback()
    > function · line 47
- settings-access.ts
  open-webui-main/src/lib/utils/settings-access.ts · 114 lines
  - canEditSystemPrompt()
    > function · line 4
  - canEditParameters()
    > function · line 7
  - canManageChats()
    > function · line 10
  - canUseApiKeys()
    > function · line 14
  - canUseNotificationTargets()
    > function · line 17
  - canUseTemporaryChats()
    > function · line 20
  - canUseChannels()
    > function · line 22
  - canUseCalls()
    > function · line 25
  - canUseWebSearch()
    > function · line 27
  - canRegenerateResponses()
    > function · line 30
  - canEditInterface()
    > function · line 32
  - isSettingsAdmin()
    > function · line 34
  - … (+1 more)
- settings-search.ts
  open-webui-main/src/lib/utils/settings-search.ts · 87 lines
  - normalizeSettingsSearch()
    > function · line 14
  - buildSettingsSearchIndex()
    > function · line 24
    - variants()
  - searchSettingsTabs()
    > function · line 75
- translationDictionary.ts
  open-webui-main/src/lib/utils/translationDictionary.ts · 80 lines
  - placeholders()
    > function · line 1
  - validateDictionary()
    > function · line 10
  - validateI18n()
    > function · line 28
  - i18nToEntries()
    > function · line 46
  - entriesToI18n()
    > function · line 57
- tasks.ts
  open-webui-main/src/lib/utils/tasks.ts · 79 lines
  - defaultTaskStatuses()
    > The workflow of a folder without statuses of its own (DEFAULT_TASK_STATUSES in models/tasks.py).
  - taskStatuses()
    > A folder's statuses, or the default workflow when it has none. */
  - taskStatusDef()
    > How a task's status looks, from its own folder's statuses (lists can mix folders). */
  - taskStatusSince()
    > When the task would have entered its status had all its time there been one stretch, as for chats. */
  - categoryColor()
    > A category's color: the one its ready-made status uses (To do gray, In progress amber, …). */
  - categoryName()
    > function · line 55
  - taskLabel()
    > "12" inside its folder, "Web 12" elsewhere. */
  - isOverdue()
    > Past its due date (before today) and not yet done or canceled. */
  - formatDue()
    > function · line 77
- theme.ts
  open-webui-main/src/lib/utils/theme.ts · 68 lines
  - getThemeColors()
    > function · line 12
  - setThemeColors()
    > function · line 20
  - applyThemeColors()
    > Keep in sync with the copy in app.html, which runs before first paint.
  - setTheme()
    > function · line 52
- documentPreview.ts
  open-webui-main/src/lib/utils/documentPreview.ts · 22 lines
  - normalizeDocumentTargetPage()
    > function · line 1
  - clampDocumentTargetPage()
    > function · line 15
- csp.ts
  open-webui-main/src/lib/utils/csp.ts · 12 lines
  - injectCsp()
    > Prepend a Content-Security-Policy <meta> tag to HTML.
- excelToTable.ts
  open-webui-main/src/lib/utils/excelToTable.ts · 897 lines
  - SheetTooLargeError
    > The preview grid is bounded; a sheet past that bound is previewed as a notice, not an error. */
  - ExcelWorkbookEditor
    > class · line 599
    - open()
    - canEdit()
    - input()
    - canUndo()
    - canRedo()
    - state()
    - dirty()
    - apply()
    - … (+8 more)
  - decodeRange()
    > function · line 17
  - tooLargeSheet()
    > function · line 23
  - readExcelWorkbook()
    > SheetJS CE reads values and number formats, but not fonts, borders or alignment.
    - sheetHead()
    - stream()
    - done()
    - color()
    - collection()
    - first()
    - enabled()
    - id()
  - esc()
    > function · line 331
  - findQuoteSheet()
    > The sheet holding the most of the quotes in a multi-sheet workbook, the first on a tie. */
    - squash()
  - excelToTable()
    > Render from cells, not sheet_to_json: formatted text, formulas and coordinates matter. */
  - cellAddress()
    > function · line 490
  - selectionBounds()
    > function · line 497
  - intersects()
    > function · line 530
  - selectionTSV()
    > Quote tabs/newlines as spreadsheet TSV; covered cells in merged ranges stay empty. */
    - quote()
    - signature()
    - key()
    - parseSpreadsheetPaste()
      > Spreadsheet clipboard text, including quoted tabs, newlines and doubled quotes. */
- realtime.ts
  open-webui-main/src/lib/utils/realtime.ts · 802 lines
  - RealtimeCall
    > One browser call, with no provider credentials and no alternate chat execution path. */
    - connect()
    - send()
    - audioEvent()
    - enqueue()
    - flush()
    - syncModel()
    - syncContext()
    - event()
    - … (+8 more)
  - getBridgeTurnState()
    > function · line 42
- onedrive-file-picker.ts
  open-webui-main/src/lib/utils/onedrive-file-picker.ts · 472 lines
  - OneDriveConfig
    > class · line 4
    - getInstance()
    - initialize()
    - ensureInitialized()
    - getCredentials()
    - getAuthorityType()
    - getSharepointUrl()
    - getSharepointTenantId()
    - getBaseUrl()
  - getToken()
    > Retrieve OneDrive access token
    - getPickerParams()
      > Get picker parameters based on account type
- voice-avatar-renderer.ts
  open-webui-main/src/lib/utils/voice-avatar-renderer.ts · 472 lines
  - createAvatarRenderer()
    > function · line 14
    - bone()
    - aim()
    - switchClip()
    - cancelGesture()
- citations.ts
  open-webui-main/src/lib/utils/citations.ts · 336 lines
  - getDocumentId()
    > A cited document is identified by its metadata source, falling back to the source id.
  - getSavedNumber()
    > function · line 8
  - getCitations()
    > Groups a message's sources into one citation per document, each with the number the
  - getPassagePreview()
    > function · line 69
  - getParagraphIds()
    > The paragraph numbers in citation identifiers such as "13". */
  - getCitedPassages()
    > The paragraphs a citation such as (13)(14) points at, in order. */
  - getQuoteSelector()
    > The W3C quote selector for a span, with the context on either side that comment anchors keep. */
  - getWords()
    > function · line 135
  - countWords()
    > function · line 147
  - getClaimSpans()
    > The sentences of the cited spans that support a claim, the answer text a citation follows,
    - idf()
  - getCitationPreview()
    > What a hovered citation shows: its title, and the cited paragraph or else the passage
  - getCitedNumbers()
    > function · line 247
  - … (+1 more)
- localizedContent.ts
  open-webui-main/src/lib/utils/localizedContent.ts · 248 lines
  - isPresent()
    > function · line 12
  - getLocaleCandidates()
    > function · line 14
  - resolveLocalizedString()
    > function · line 23
  - resolveLocalizedResource()
    > function · line 37
  - resolveLocalizedFunction()
    > function · line 48
    - s()
    - localizeValvesSchema()
      > This is a display-only copy: identifiers, defaults and submitted values stay untouched.
    - valveTranslationSource()
    - modelControlTranslationSource()
    - localizeModelControls()
    - resolveLocalizedModelName()
    - resolveLocalizedModelDescription()
    - resolveLocalizedPromptSuggestions()
  - resolveLocalizedModelPromptSuggestions()
    > function · line 219
  - pruneEmptyLocaleEntries()
    > function · line 230
- audio.ts
  open-webui-main/src/lib/utils/audio.ts · 229 lines
  - AudioQueue
    > class · line 13
    - setId()
    - setPlaybackRate()
    - enqueue()
    - play()
    - next()
    - stop()
    - destroy()
  - stopNotificationVoices()
    > function · line 163
  - setNotificationSoundEnabled()
    > function · line 175
  - unlockNotificationAudio()
    > Unlock inside a user gesture so later background completions can make sound.
  - playNotificationSound()
    > function · line 198
- google-drive-picker.ts
  open-webui-main/src/lib/utils/google-drive-picker.ts · 221 lines
  - getCredentials()
    > Function to fetch credentials from backend config
  - validateCredentials()
    > Validate required credentials
  - loadGoogleDriveApi()
    > function · line 36
  - loadGoogleAuthApi()
    > function · line 58
  - getAuthToken()
    > function · line 72
  - initialize()
    > function · line 98
  - downloadGoogleDriveFile()
    > Download file from Google Drive
  - createPicker()
    > function · line 160
- contextUsage.ts
  open-webui-main/src/lib/utils/contextUsage.ts · 202 lines
  - estimateTokens()
    > function · line 22
  - estimateOutputTokens()
    > function · line 47
  - estimateMessagesTokens()
    > function · line 56
  - captureUsageCheckpoint()
    > function · line 75
  - estimateUsageGrowth()
    > function · line 83
  - getContextSummary()
    > function · line 94
  - withoutUsage()
    > function · line 99
  - applyLatestSummaryCheckpoint()
    > function · line 105
  - estimateRequestTokens()
    > function · line 169
  - getContextBreakdown()
    > function · line 188
- channelMentions.ts
  open-webui-main/src/lib/utils/channelMentions.ts · 134 lines
  - mentionAttributes()
    > function · line 13
  - mentionTextBlocks()
    > function · line 19
  - getMentionUserQueries()
    > function · line 40
    - resolveMentions()
    - getChannelMentionCandidates()
- … and 26 more files

## Src / Lib / Open Webui Main / Utils
12 files · 64 symbols · open-webui-main/src/lib/utils/
[Related: Src / Lib / Open Webui Main / Utils]
[Related: Open Webui Main / Open Webui Main]
[Related: Open Webui Main / Open Webui Main]
- comments/package.ts
  open-webui-main/src/lib/utils/comments/package.ts · 131 lines
  - OfficePackage
    > class · line 37
    - open()
    - xml()
    - read()
    - relationships()
    - main()
    - checkContent()
  - elements()
    > function · line 3
  - children()
    > function · line 5
  - attr()
    > function · line 7
  - text()
    > function · line 9
  - resolvePart()
    > function · line 19
  - presentationSlides()
    > function · line 113
- comments/types.ts
  open-webui-main/src/lib/utils/comments/types.ts · 69 lines
  - supportsComments()
    > function · line 30
  - commentThreads()
    > Broken parent links must not make a comment disappear from the thread list. */
  - commentLocation()
    > function · line 57
- comments/highlights.ts
  open-webui-main/src/lib/utils/comments/highlights.ts · 307 lines
  - highlightRange()
    > Use DOM text ranges so highlight edges follow actual glyph layout, including zoom. */
  - commentPin()
    > function · line 40
  - textIndex()
    > The text under a container with whitespace removed, mapped back to its nodes. */
  - squash()
    > function · line 99
  - rangeOf()
    > The range of a quote in the indexed text. Where it appears more than once, the place whose
  - findTextRange()
    > function · line 135
  - quoteLines()
    > The lines of a retrieved Markdown passage, as they would read on the source page. */
  - markRange()
    > Mark a text range without making it a comment target. */
  - markAt()
    > The quote mark under a point. Marks ignore the pointer so the text under them stays selectable. */
  - quoteMarks()
    > Mark quotes in any preview drawn as real text, such as a Word document or a sheet.
    - redraw()
    - observe()
    - draw()
    - hover()
    - leave()
- visualizations/runtime.ts
  open-webui-main/src/lib/utils/visualizations/runtime.ts · 270 lines
  - visualizationRuntime()
    > This function is serialized into the opaque iframe. Keep it independent of module globals.
    - send()
    - fail()
    - appendScript()
    - contextChanged()
    - scheduleHeight()
    - prepare()
    - reconcile()
    - receive()
    - … (+1 more)
- visualizations/arguments.ts
  open-webui-main/src/lib/utils/visualizations/arguments.ts · 224 lines
  - parseVisualizationArguments()
    > function · line 10
  - createStringFieldDecoder()
    > Only root string values are exposed. Incomplete JSON is never repaired or executed.
    - reset()
  - createVisualizationArgumentDecoder()
    > function · line 212
- visualizations/safeCut.ts
  open-webui-main/src/lib/utils/visualizations/safeCut.ts · 43 lines
  - findSafeCut()
    > Buffer incomplete markup rather than asking the browser to repair partial attributes or CSS.
- comments/office.ts
  open-webui-main/src/lib/utils/comments/office.ts · 245 lines
  - status()
    > function · line 5
  - result()
    > function · line 11
  - word()
    > function · line 16
  - workbookNotes()
    > function · line 93
  - spreadsheet()
    > function · line 108
  - presentation()
    > function · line 160
  - readOfficeComments()
    > function · line 233
- visualizations/frame.ts
  open-webui-main/src/lib/utils/visualizations/frame.ts · 103 lines
  - visualizationDocument()
    > function · line 16
  - getVisualizationVendor()
    > function · line 26
  - repairVisualizationScript()
    > function · line 43
  - repairVisualizationHtml()
    > function · line 95
- comments/pdf.ts
  open-webui-main/src/lib/utils/comments/pdf.ts · 97 lines
  - pdfComments()
    > function · line 37
  - readPdfComments()
    > function · line 81
- visualizations/dispatch.ts
  open-webui-main/src/lib/utils/visualizations/dispatch.ts · 76 lines
  - callEntries()
    > Slice complete or still-streaming members without interpreting braces inside JSON strings.
    - getDispatchedVisualizationPreviews()
- comments/pdfAnchors.ts
  open-webui-main/src/lib/utils/comments/pdfAnchors.ts · 31 lines
  - normalized()
    > function · line 8
  - mapWordComments()
    > Match only a unique saved passage. Ambiguous/absent matches remain document-level comments. */
- comments/wordAnchors.ts
  open-webui-main/src/lib/utils/comments/wordAnchors.ts · 27 lines
  - wordAnchors()
    > Boundary strings are the docx-preview 0.4.0 renderer contract, tested in a browser. */

## Marked
10 files · 33 symbols · open-webui-main/src/lib/utils/marked/
- katex-extension.ts
  open-webui-main/src/lib/utils/marked/katex-extension.ts · 205 lines
  - escapeRegex()
    > function · line 28
  - generateRegexRules()
    > function · line 32
  - isAllowedTrailing()
    > function · line 64
  - isBlockBoundary()
    > function · line 67
  - findClosingDelimiter()
    > function · line 70
  - tokenizeDisplayMath()
    > function · line 84
  - katexStart()
    > function · line 113
  - katexTokenizer()
    > function · line 142
  - inlineKatex()
    > function · line 174
  - blockKatex()
    > function · line 190
- extension.ts
  open-webui-main/src/lib/utils/marked/extension.ts · 146 lines
  - findMatchingClosingTag()
    > Helper function to find matching closing tag
  - parseAttributes()
    > Function to parse attributes from tag
  - detailsTokenizer()
    > function · line 32
  - detailsStart()
    > function · line 71
  - lheadingTokenizer()
    > function · line 75
  - detailsRenderer()
    > function · line 90
  - detailsExtension()
    > Extension wrapper function
  - underlineRenderer()
    > function · line 114
  - underlineExtension()
    > function · line 118
- mention-extension.ts
  open-webui-main/src/lib/utils/marked/mention-extension.ts · 87 lines
  - escapeHtml()
    > function · line 11
  - mentionStart()
    > function · line 18
  - mentionRenderer()
    > function · line 24
  - mentionExtension()
    > function · line 51
- citation-extension.ts
  open-webui-main/src/lib/utils/marked/citation-extension.ts · 71 lines
  - citationExtension()
    > function · line 1
- colon-fence-extension.ts
  open-webui-main/src/lib/utils/marked/colon-fence-extension.ts · 67 lines
  - parseAttributes()
    > function · line 12
  - colonFenceTokenizer()
    > function · line 20
  - colonFenceStart()
    > function · line 43
  - colonFenceRenderer()
    > function · line 48
  - colonFenceExtension()
    > function · line 52
- footnote-extension.ts
  open-webui-main/src/lib/utils/marked/footnote-extension.ts · 42 lines
  - escapeHtml()
    > function · line 4
  - footnoteExtension()
    > function · line 11
- ruby-extension.ts
  open-webui-main/src/lib/utils/marked/ruby-extension.ts · 34 lines
  - rubyExtension()
    > function · line 7
- strikethrough-extension.ts
  open-webui-main/src/lib/utils/marked/strikethrough-extension.ts · 30 lines
- task-list-renderer.ts
  open-webui-main/src/lib/utils/marked/task-list-renderer.ts · 27 lines
- empty-task-extension.ts
  open-webui-main/src/lib/utils/marked/empty-task-extension.ts · 21 lines
  - toTask()
    > GFM wants text after "( )"; keep an empty task a checkbox so editors round-trip it.

## Static
1 file · 0 symbols · open-webui-main/static/static/
- loader.js
  open-webui-main/static/static/loader.js · 1 lines
