import React, { useState } from "react";
import { postOrder } from "../api";

export function CheckoutPanel({ customerId }: { customerId: string }) {
  const [coupon, setCoupon] = useState("");
  const [status, setStatus] = useState("idle");

  async function submitCheckout() {
    setStatus("pending");
    await postOrder(customerId, [{ sku: "SKU-1", quantity: 1, unit_price: 25 }]);
    setStatus("done");
  }

  return (
    <section>
      <input value={coupon} onChange={(e) => setCoupon(e.target.value)} placeholder="Coupon" />
      <button onClick={submitCheckout}>Checkout ({status})</button>
    </section>
  );
}
