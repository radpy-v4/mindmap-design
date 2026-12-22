# Sample Shop — Priority Findings & Fix Plan

## Summary Table

| Code | Severity | Module / Target | Summary |
| :--- | :--- | :--- | :--- |
| SHOP-01 | 🔴 Critical | `OrderService.process_checkout` | Payment TimeoutError is swallowed before persisting order |
| SHOP-05 | 🔴 Critical | `OrderRepository.save` | Non-atomic multi-table insert in OrderRepository.save without transaction rollback |
| SHOP-02 | 🟡 Medium | `OrderService.process_checkout` | Silent exception swallow when sending receipt email |
| SHOP-04 | 🟢 Low | `create_app` | Missing idempotency key on POST /checkout |

---

## Deterministic Remediation Plan

> Ordered topologically so core/high-fan-in contracts are stabilized before downstream callers (explicit `depends_on` overrides structural edges for caller-prep migrations).

### Remediation Dependency Flow

```mermaid
flowchart TD
  F_1_SHOP_05["1. SHOP-05 (🔴 HUB)\nOrderRepository.save"]
  F_2_SHOP_01["2. SHOP-01 (🔴 HUB)\nOrderService.process_checkout"]
  F_3_SHOP_02["3. SHOP-02 (🔴 HUB)\nOrderService.process_checkout"]
  F_1_SHOP_05 --> F_2_SHOP_01
  F_1_SHOP_05 -.-> F_3_SHOP_02
```

### Cross-Module Impact Matrix

| Code | Node Role | Module | Fan-In (File / Sym) | Impacted Modules | Downstream Findings |
| :--- | :--- | :--- | :---: | :--- | :--- |
| `SHOP-05` | 🔴 HUB | DB | `2 / 2` | `src_shop`, `src_shop_api`, `src_shop_services` | `SHOP-01`, `SHOP-02` |
| `SHOP-01` | 🔴 HUB | Services | `2 / 1` | `src_shop`, `src_shop_api` | — |
| `SHOP-02` | 🔴 HUB | Services | `2 / 1` | `src_shop`, `src_shop_api` | — |

### Phase & Topological Fix Order

| # | Phase / Wave | Code | Severity | Node Role | Module | Location / Target | Prerequisites |
| --: | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | 1 | `SHOP-05` | 🔴 Critical | 🔴 HUB | DB | `src/shop/db/repository.py:16 (OrderRepository.save)` | — |
| 2 | 2 | `SHOP-01` | 🔴 Critical | 🔴 HUB | Services | `src/shop/services/orders.py:52 (OrderService.process_checkout)` | `SHOP-05` |
| 3 | 2 | `SHOP-02` | 🟡 Medium | 🔴 HUB | Services | `src/shop/services/orders.py:58 (OrderService.process_checkout)` | `SHOP-05 (graph)` |

---

## Detailed Findings & Solutions

### 1. SHOP-01 — Payment TimeoutError is swallowed before persisting order
* **Severity:** 🔴 Critical
* **Location:** `src/shop/services/orders.py:52` (`OrderService.process_checkout`)
* **Explanation:** Catching TimeoutError with pass lets repo.save(order) run even when payment failed or timed out, creating an unpaid confirmed order.
* **Concrete Solution:** Abort checkout and release reserved stock if payments.charge raises TimeoutError.
  ```python
  # Before / Problematic:
          try:
              self.payments.charge(customer_id, order.total)
          except TimeoutError:
              pass

  # After / Recommended:
          try:
              self.payments.charge(customer_id, order.total)
          except TimeoutError as exc:
              raise RuntimeError("Payment timed out; order not saved") from exc
  ```

### 2. SHOP-05 — Non-atomic multi-table insert in OrderRepository.save without transaction rollback
* **Severity:** 🔴 Critical
* **Location:** `src/shop/db/repository.py:16` (`OrderRepository.save`)
* **Explanation:** Inserting into orders and looping over order_items without a transaction context leaves partial orphan orders if any line insert fails before commit.
* **Concrete Solution:** Wrap the orders + order_items inserts inside `with self.conn:` so SQLite commits atomically or rolls back on failure.
  ```python
  # Before / Problematic:
          cur = self.conn.execute("INSERT INTO orders (customer_id, total) VALUES (?, ?)", (order.customer_id, order.total))
          for item in order.items:
              self.conn.execute("INSERT INTO order_items (order_id, sku, quantity, unit_price) VALUES (?, ?, ?, ?)",
                                (cur.lastrowid, item.sku, item.quantity, item.unit_price))
          self.conn.commit()

  # After / Recommended:
          with self.conn:
              cur = self.conn.execute("INSERT INTO orders (customer_id, total) VALUES (?, ?)", (order.customer_id, order.total))
              for item in order.items:
                  self.conn.execute("INSERT INTO order_items (order_id, sku, quantity, unit_price) VALUES (?, ?, ?, ?)",
                                    (cur.lastrowid, item.sku, item.quantity, item.unit_price))
  ```

### 3. SHOP-02 — Silent exception swallow when sending receipt email
* **Severity:** 🟡 Medium
* **Location:** `src/shop/services/orders.py:58` (`OrderService.process_checkout`)
* **Explanation:** Receipt delivery failures are ignored via except Exception: pass without logging or queuing a retry.
* **Concrete Solution:** Log a warning with order context so failed notifications can be retried.
  ```python
  # Before / Problematic:
          try:
              self.notifier.send_receipt(customer_id, order.total)
          except Exception:
              pass
  ```

### 4. SHOP-04 — Missing idempotency key on POST /checkout
* **Severity:** 🟢 Low
* **Location:** `src/shop/api/routes.py:19` (`create_app`)
* **Explanation:** Retrying POST /checkout after a network timeout can charge the customer twice because no idempotency key is checked or persisted.
* **Concrete Solution:** Accept an Idempotency-Key header and deduplicate checkout requests before calling OrderService.process_checkout.

---

## Verified Intentional / False Positives

- ✅ Intentional **`OrderService.process_checkout`** `src/shop/services/orders.py:34` — Intentional None return for empty cart Return type is explicitly Order | None; returning None early when raw_items is empty avoids charging or persisting an empty order.
