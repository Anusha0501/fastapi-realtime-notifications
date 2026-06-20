# FastAPI Real-Time Notification System

This repository is a study-friendly implementation of real-time user notifications with **FastAPI**, **WebSockets**, and **Redis Pub/Sub**. It is designed to teach the trade-offs first, then show a small production-shaped implementation.

## Concepts Before Coding

### Polling

Polling means the browser or mobile app asks the server for updates on a fixed interval, for example every 5 seconds.

```mermaid
sequenceDiagram
    participant Client
    participant API
    loop Every N seconds
        Client->>API: GET /notifications?since=last_seen_id
        API-->>Client: 200 OK [new notifications or empty list]
    end
```

**Use polling when:**

- Updates are infrequent.
- A delay of several seconds or minutes is acceptable.
- You want the simplest implementation and easiest infrastructure.

**Avoid polling when:** many clients need low-latency updates, because empty requests waste CPU, bandwidth, and database capacity.

### Long Polling

Long polling is still HTTP request/response, but the server holds the request open until data is available or a timeout occurs.

```mermaid
sequenceDiagram
    participant Client
    participant API
    Client->>API: GET /notifications/wait
    Note over API: Hold request until event or timeout
    API-->>Client: 200 OK [notification]
    Client->>API: Immediately open next wait request
```

**Use long polling when:**

- WebSockets are blocked by an enterprise proxy or legacy network.
- You want near-real-time delivery while staying close to HTTP semantics.
- Your update rate is moderate.

**Avoid long polling when:** bidirectional messaging is needed or you expect very high concurrency, because each client keeps an HTTP request open.

### Server-Sent Events (SSE)

SSE keeps one HTTP response open and streams text events from server to client.

```mermaid
sequenceDiagram
    participant Client
    participant API
    Client->>API: GET /events Accept: text/event-stream
    API-->>Client: event: notification\ndata: {...}
    API-->>Client: event: notification\ndata: {...}
```

**Use SSE when:**

- Communication is mostly server-to-client.
- You want automatic browser reconnection through `EventSource`.
- You prefer HTTP-friendly streaming over full-duplex sockets.

**Avoid SSE when:** clients must frequently send messages on the same channel, or when target platforms lack good SSE support.

### WebSockets

WebSockets upgrade an HTTP connection into a persistent, full-duplex TCP-based channel.

```mermaid
sequenceDiagram
    participant Client
    participant API
    Client->>API: WebSocket handshake /ws/{user_id}
    API-->>Client: 101 Switching Protocols
    API-->>Client: notification JSON
    Client-->>API: ping / ack / client event
```

**Use WebSockets when:**

- You need low-latency delivery.
- You need bidirectional communication.
- Users can have multiple live sessions that should all receive the same event.

**Avoid WebSockets when:** updates are rare, infrastructure cannot support long-lived connections, or simple polling is good enough.

## What This Build Implements

1. A user connects to `GET ws://localhost:8000/ws/{user_id}`.
2. FastAPI stores the socket in a per-user `ConnectionManager`.
3. A producer sends `POST /notifications` with a `user_id`, `title`, and `message`.
4. The API publishes the notification into Redis Pub/Sub.
5. The Redis listener receives the message and delivers it to every active socket for that user.

```mermaid
flowchart LR
    Producer[Producer / Backend Job] -->|POST /notifications| API[FastAPI API]
    API -->|PUBLISH notifications| Redis[(Redis Pub/Sub)]
    Redis -->|message| Listener[Redis Listener Task]
    Listener --> Manager[Connection Manager]
    Manager -->|send_json| WS1[User WebSocket Tab 1]
    Manager -->|send_json| WS2[User WebSocket Mobile]
```

## Architecture Notes

### Components

- `app/main.py` creates the FastAPI application, starts the Redis listener during lifespan startup, exposes the HTTP notification endpoint, and exposes the WebSocket endpoint.
- `app/connection_manager.py` owns active WebSocket connections grouped by `user_id`.
- `app/redis_pubsub.py` wraps Redis publishing and background subscription.
- `app/schemas.py` defines request and delivery models.

### Why Redis Pub/Sub?

A single-process WebSocket map works only until you run multiple API workers or multiple containers. Redis Pub/Sub gives all app instances a shared event bus:

```mermaid
flowchart TB
    Job[Worker / Payment Service / Admin API] --> Redis[(Redis Pub/Sub Channel)]
    Redis --> API1[API Instance A]
    Redis --> API2[API Instance B]
    API1 --> UserA[Connected Users on A]
    API2 --> UserB[Connected Users on B]
```

### Delivery Semantics

This example is **real-time best effort**:

- If the user is connected, the notification is pushed immediately.
- If the user is disconnected, Redis Pub/Sub does not store the notification for later.
- Production systems usually combine Pub/Sub with durable storage such as PostgreSQL, Redis Streams, Kafka, or a notifications table.

### Scaling Notes

- Use sticky sessions only if an external bus is not available; Redis removes that need for fan-out.
- Add authentication before accepting a WebSocket. Do not trust a raw `user_id` path parameter in production.
- Add rate limits for notification producers.
- Add heartbeat/ping handling for stale connections.
- Persist notifications if offline delivery, read receipts, or audit history are required.

## Run Locally

### With Docker Compose

```bash
docker compose up --build
```

### Without Docker

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e .
redis-server
uvicorn app.main:app --reload
```

## Try It

Open a WebSocket client:

```bash
websocat ws://localhost:8000/ws/user-123
```

Send a notification:

```bash
curl -X POST http://localhost:8000/notifications \
  -H 'content-type: application/json' \
  -d '{"user_id":"user-123","title":"Order shipped","message":"Your order is on the way."}'
```

Check active connections:

```bash
curl http://localhost:8000/connections
```

## Interview Questions

1. What is the difference between polling and long polling?
2. Why can frequent polling overload a backend even when there are no new events?
3. When would you choose SSE over WebSockets?
4. What does full-duplex communication mean?
5. Why does a connection manager keep sockets grouped by user?
6. What problem does Redis Pub/Sub solve when there are multiple FastAPI instances?
7. What delivery guarantees does Redis Pub/Sub provide, and what does it not provide?
8. How would you support offline notifications?
9. How would you authenticate a WebSocket connection?
10. How would you detect and clean up stale WebSocket connections?
11. What happens when one user opens the app in three browser tabs?
12. How would you horizontally scale this system to thousands of connected users?
13. Why might you choose Redis Streams or Kafka instead of Redis Pub/Sub?
14. How would you add read receipts?
15. What metrics would you collect for this system?

## Suggested Learning Phases

- **Phase 1:** Learn communication patterns: polling, long polling, SSE, WebSockets.
- **Phase 2:** Build the WebSocket connection manager.
- **Phase 3:** Add the notification publishing API.
- **Phase 4:** Add Redis Pub/Sub for multi-instance fan-out.
- **Phase 5:** Add production hardening: auth, durable storage, metrics, and retries.
