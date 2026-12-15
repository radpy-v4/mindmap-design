// Shopping cart view with a checkout button.
import { createOrder } from "../api";

export function Cart({ items }: { items: unknown[] }) {
  const checkout = () => createOrder("demo", items);
  return <button onClick={checkout}>Checkout</button>;
}
