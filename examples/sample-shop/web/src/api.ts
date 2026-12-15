// Thin client for the shop HTTP API.
export async function createOrder(customerId: string, items: unknown[]) {
  const res = await fetch("/orders", { method: "POST", body: JSON.stringify({ customer_id: customerId, items }) });
  return res.json();
}
