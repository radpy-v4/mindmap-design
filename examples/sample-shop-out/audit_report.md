# Sample Shop — Priority Findings & Fix Plan

## Summary Table

| Code | Severity | Module / Target | Summary |
| :--- | :--- | :--- | :--- |
| SHOP-01 | 🔴 Critical | `OrderService.process_checkout` | Payment TimeoutError is swallowed before persisting order |
| SHOP-02 | 🟡 Medium | `OrderService.process_checkout` | Silent exception swallow when sending receipt email |
| SHOP-04 | 🟢 Low | `create_app` | Missing idempotency key on POST /checkout |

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

### 2. SHOP-02 — Silent exception swallow when sending receipt email
* **Severity:** 🟡 Medium
* **Location:** `src/shop/services/orders.py:59` (`OrderService.process_checkout`)
* **Explanation:** Receipt delivery failures are ignored via except Exception: pass without logging or queuing a retry.
* **Concrete Solution:** Log a warning with order context so failed notifications can be retried.

### 3. SHOP-04 — Missing idempotency key on POST /checkout
* **Severity:** 🟢 Low
* **Location:** `src/shop/api/routes.py:19` (`create_app`)
* **Explanation:** Retrying POST /checkout after a network timeout can charge the customer twice because no idempotency key is checked or persisted.
* **Concrete Solution:** Accept an Idempotency-Key header and deduplicate checkout requests before calling OrderService.process_checkout.

---

## Verified Intentional / False Positives

- ✅ Intentional **`OrderService.process_checkout`** `src/shop/services/orders.py:34` — Intentional None return for empty cart Return type is explicitly Order | None; returning None early when raw_items is empty avoids charging or persisting an empty order.
