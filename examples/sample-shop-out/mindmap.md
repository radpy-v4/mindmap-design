# Sample Shop

17 files · 25 symbols · 7 modules

## Shop
2 files · 1 symbols · src/shop/
[Related: Services]
[Related: DB]
[Related: API]
- main.py
  src/shop/main.py · 17 lines
  > Application entry point: wires the API to the services.
  - main()
    > Start the HTTP server.
- __init__.py
  src/shop/__init__.py · 2 lines
  > Sample shop: a tiny order-processing backend used by the MindMap Design demo.

## API
3 files · 6 symbols · src/shop/api/
[Related: Services]
- routes.py
  src/shop/api/routes.py · 36 lines
  > HTTP routes for orders and checkout.
  - POST /orders
  - GET /orders/<order_id>
  - App
    > Minimal stand-in for a web framework application.
    - post()
    - get()
    - run()
      > Serve forever.
  - create_app()
    > Build the web application and register routes.
- schemas.py
  src/shop/api/schemas.py · 12 lines
  > Request validation models for the HTTP layer.
  - OrderRequest
    > Body of POST /orders.
- __init__.py
  src/shop/api/__init__.py · 1 lines

## DB
2 files · 4 symbols · src/shop/db/
[Related: Domain]
- repository.py #focal
  src/shop/db/repository.py · 26 lines · Tables used: order_items, orders
  > SQLite persistence for orders.
  - OrderRepository
    > Stores and loads orders.
    - save()
      > Insert the order and its lines.
    - find()
      > Fetch one order.
- __init__.py
  src/shop/db/__init__.py · 1 lines

## Domain
3 files · 3 symbols · src/shop/domain/
- models.py #focal
  src/shop/domain/models.py · 22 lines
  > Core business entities.
  - OrderItem
    > One line of an order.
  - Order
    > A customer order.
- pricing.py
  src/shop/domain/pricing.py · 17 lines
  > Pure pricing rules (no I/O).
  - calculate_total()
    > Sum the order lines, applying the bulk discount.
- __init__.py
  src/shop/domain/__init__.py · 1 lines

## Services
3 files · 6 symbols · src/shop/services/
[Related: Domain]
[Related: DB]
- orders.py #focal
  src/shop/services/orders.py · 28 lines
  > Order workflow: price, charge, persist.
  - OrderService
    > Coordinates pricing, payment and persistence for an order.
    - place_order()
      > Validate items, compute the total, take payment and store the order.
    - get_order()
      > Load an order by id.
- payments.py
  src/shop/services/payments.py · 12 lines
  > Payment provider integration.
  - PaymentGateway
    > Talks to the (fake) payment provider.
    - charge()
      > Charge a customer; raises on failure.
- __init__.py
  src/shop/services/__init__.py · 1 lines

## Tests
1 file · 1 symbols · tests/
[Related: Domain]
- test_pricing.py
  tests/test_pricing.py · 10 lines
  > Pricing rule tests.
  - test_bulk_discount()
    > Ten or more units get 10% off.

## Web
3 files · 4 symbols · web/src/
- components/Cart.tsx
  web/src/components/Cart.tsx · 8 lines
  - Cart()
    > function · line 4
  - checkout()
    > function · line 5
- api.ts
  web/src/api.ts · 6 lines
  - createOrder()
    > Thin client for the shop HTTP API.
- App.tsx
  web/src/App.tsx · 7 lines
  - App()
    > function · line 4
