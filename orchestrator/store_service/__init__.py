"""The store service llmcf-store and its one client (docs/DESIGN.md, Secrets, sign-in and accounts: the account llmcf).

protocol.py (the messages), channel.py (the socket or named pipe, the caller named by the system), folders.py (each
person's folder and its rights), service.py (the service, `python -m orchestrator.store_service`) and client.py (the
one client every part of the framework uses).
"""
