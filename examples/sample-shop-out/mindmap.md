# Sample Shop

22 files · 41 symbols · 10 modules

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
[Related: Auth]
- routes.py
  src/shop/api/routes.py · 50 lines
  > HTTP routes for orders and checkout.
  - POST /orders
  - POST /checkout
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

## Auth
1 file · 2 symbols · src/shop/auth/
- tokens.py
  src/shop/auth/tokens.py · 15 lines
  > Bearer token verification for protected checkout routes.
  - AuthGuard
    > Validates session tokens and extracts the acting customer id.
    - verify_token()
      > Return the customer id if ``token`` is a valid bearer token.

## DB
3 files · 9 symbols · src/shop/db/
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
- inventory_repo.py
  src/shop/db/inventory_repo.py · 31 lines · Tables used: coupons, inventory
  > SQLite persistence for inventory and discount coupons.
  - InventoryRepository
    > Tracks available SKU stock and validates discount coupons.
    - get_stock()
      > Return available stock units for a SKU.
    - reserve()
      > Reserve stock units if enough inventory exists.
    - lookup_coupon()
      > Return discount percentage (0.0 if inactive or missing).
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

## Inventory
1 file · 4 symbols · src/shop/inventory/
[Related: DB]
- stock.py
  src/shop/inventory/stock.py · 27 lines
  > Stock reservation and release helpers.
  - StockManager
    > Coordinates SKU stock checks and reservations.
    - reserve_item()
      > Reserve ``quantity`` units for ``sku`` if stock is available.
    - discount_for()
      > Look up an active coupon discount ratio.

## Notifications
1 file · 2 symbols · src/shop/notifications/
- mailer.py
  src/shop/notifications/mailer.py · 14 lines
  > Order confirmation and receipt notifications.
  - ReceiptNotifier
    > Dispatches order confirmation receipts.
    - send_receipt()
      > Send an order receipt to the customer.

## Services
3 files · 7 symbols · src/shop/services/
[Related: Domain]
[Related: Notifications]
[Related: Inventory]
- orders.py #focal
  src/shop/services/orders.py · 67 lines · Tables used: inventory
  > Order workflow: price, reserve stock, charge, persist, notify.
  - OrderService
    > Coordinates pricing, stock reservation, payment and persistence for an order.
    - place_order()
      > Validate items, compute the total, take payment and store the order.
    - process_checkout()
      > Full checkout flow with stock check, discount, payment and receipt.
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
4 files · 6 symbols · web/src/
- api.ts
  web/src/api.ts · 6 lines
  - createOrder()
    > Thin client for the shop HTTP API.
- components/Cart.tsx
  web/src/components/Cart.tsx · 8 lines
  - Cart()
    > function · line 4
  - checkout()
    > function · line 5
- components/CheckoutPanel.tsx
  web/src/components/CheckoutPanel.tsx · 21 lines
  - CheckoutPanel()
    > function · line 4
  - submitCheckout()
    > function · line 8
- App.tsx
  web/src/App.tsx · 7 lines
  - App()
    > function · line 4
