import { useState } from "react";
import { Link } from "react-router-dom";
import { Check, Clock3, Copy, CircleAlert } from "lucide-react";
import { Button } from "./components/ui/button";
import { Input } from "./components/ui/input";
import { BackLink, Empty, Errors, ProductPhoto } from "./common";
import { beginPayment, displayDate, money, orderUrl, useStore } from "./store";

function Summary({ lines, total }) {
  return <>
    <ul className="[&_li]:flex [&_li]:items-center [&_li]:gap-3.5 [&_li]:border-b [&_li]:border-border [&_li]:py-4">{lines.map((item, index) => <li key={index}>
      <ProductPhoto image={item.image} name="" className="aspect-square w-[clamp(48px,9vw,70px)] shrink-0 rounded-lg bg-[#edf1ec] object-cover max-[700px]:w-[52px]" />
      <div className="min-w-0 flex-1 [&_a]:font-semibold [&_a:hover]:underline [&_p]:text-muted-foreground"><strong>{item.name}</strong><p>Quantity: {item.quantity}</p></div>
      <strong>{money(item.subtotal)}</strong>
    </li>)}</ul>
    <div className="my-5 flex items-center justify-between gap-3 text-lg [&_strong]:text-2xl [&_strong]:tabular-nums"><span>Total</span><strong>{money(total)}</strong></div>
  </>;
}

export function Checkout({ data }) {
  const { submit, busy, user } = useStore();
  async function pay(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const email = fields.get("email");
    fields.delete("email");
    await submit("/checkout/", fields, page => {
      if (page.page !== "order" || !page.data.canPay) return false;
      // Retrying or returning after a provider error should land on this saved order.
      window.history.replaceState(window.history.state, "", page.url);
      beginPayment(page.data.reference, email, page.csrf);
      return true;
    });
  }
  return <section className="py-[clamp(1.7rem,4vw,3.8rem)] [&_h1]:mb-6 [&_h1]:text-[clamp(2rem,4vw,3.15rem)] [&_h1]:font-bold [&_h1]:leading-tight [&_h1]:tracking-tight"><BackLink to="/cart/">Cart</BackLink><h1>Checkout</h1>
    <form className="grid items-start gap-[clamp(2rem,6vw,5rem)] min-[701px]:grid-cols-[1.1fr_1fr] max-[700px]:gap-6" onSubmit={pay}>
      <div className="grid content-start gap-4 [&_label]:grid [&_label]:gap-2 [&_label]:font-semibold [&_input]:w-full [&_textarea]:w-full [&_input]:font-normal [&_textarea]:font-normal"><label>Email address<Input name="email" type="email" maxLength={254} autoComplete="email" required defaultValue={user?.email} /></label>
        <label>Delivery address<textarea name="address" autoComplete="street-address" maxLength={300} required defaultValue={data.address} rows={4} /></label>
        <Errors errors={data.errors} name="address" /><Errors errors={data.errors} name="token" />
        <input name="token" type="hidden" value={data.token} />
      </div>
      <aside className="rounded-xl border border-border p-[clamp(1rem,3vw,1.8rem)] [&_h2]:mb-2 [&_h2]:text-2xl [&_h2]:font-bold"><h2>Order summary</h2>
        <Summary total={data.total} lines={data.lines.map(l => ({ ...l, name: l.product.name, image: l.product.image }))} />
        <Button className="w-full" type="submit" size="lg" disabled={busy}>Pay {money(data.total)} with Paystack</Button>
        <p className="mt-2.5 text-center text-sm text-muted-foreground">Use test payment details on Paystack’s hosted checkout.</p></aside>
    </form></section>;
}

export function Orders({ data }) {
  return <section className="py-[clamp(1.7rem,4vw,3.8rem)] [&_h1]:mb-6 [&_h1]:text-[clamp(2rem,4vw,3.15rem)] [&_h1]:font-bold [&_h1]:leading-tight [&_h1]:tracking-tight mx-auto max-w-[43rem]"><BackLink /><h1>Your orders</h1>
    {data.orders.length ? <ul className="[&_a]:flex [&_a]:items-center [&_a]:justify-between [&_a]:gap-4 [&_a]:border-b [&_a]:border-border [&_a]:px-2 [&_a]:py-4 [&_a:hover]:bg-accent [&_span]:mt-1 [&_span]:block [&_span]:text-muted-foreground">{data.orders.map(o => <li key={o.reference}>
      <Link to={orderUrl(o.reference)}><div><strong>{displayDate(o.created)}</strong><span>{o.statusLabel}</span></div><strong>{money(o.total)}</strong></Link>
    </li>)}</ul> : <Empty title="You have no orders yet">Your orders and payment receipts will appear here.</Empty>}
  </section>;
}

function Reference({ label, value }) {
  const [copied, setCopied] = useState(false);
  return <div className="mt-3 grid gap-1 border-t border-border pt-3 text-sm [&>span]:text-muted-foreground [&>div]:flex [&>div]:items-center [&>div]:justify-between [&>div]:gap-2 [&_code]:wrap-anywhere [&_p]:wrap-anywhere"><span>{label}</span><div><code>{value}</code>
    {navigator.clipboard && <Button variant="ghost" size="icon-sm" aria-label={"Copy " + label.toLowerCase()}
      onClick={async () => { try { await navigator.clipboard.writeText(value); setCopied(true); } catch { setCopied(false); } }}>
      {copied ? <Check /> : <Copy />}</Button>}</div></div>;
}

export function Order({ data }) {
  const { user, csrf } = useStore();
  const latest = data.latest;
  const paid = Boolean(data.receipt);
  const review = latest?.status === "review";
  const cancelled = data.status === "cancelled";
  const pending = latest?.status === "pending" && !cancelled;
  const failed = latest?.status === "failed" && !cancelled;
  let heading = data.statusLabel;
  if (review) heading = "Payment under review";
  else if (paid) heading = "Payment received";
  else if (pending) heading = "Confirming payment";
  else if (failed) heading = "Payment unsuccessful";
  else if (cancelled) heading = "Order cancelled";
  return <section className="py-[clamp(1.7rem,4vw,3.8rem)] [&_h1]:mb-6 [&_h1]:text-[clamp(2rem,4vw,3.15rem)] [&_h1]:font-bold [&_h1]:leading-tight [&_h1]:tracking-tight mx-auto max-w-[34rem]"><BackLink to="/orders/">Your orders</BackLink>
    <div className="mt-2 mb-7 text-center [&_h1]:mt-3 [&_h1]:mb-1"><span className={`inline-grid size-12 place-items-center rounded-full ${paid ? "bg-[#d7f0d8] text-primary" : "bg-[#edf1ec]"}`}>{paid ? <Check /> : review || cancelled || failed ? <CircleAlert /> : <Clock3 />}</span>
      <h1>{heading}</h1><strong className="text-[clamp(2.3rem,5vw,3.6rem)] font-bold tracking-tight text-primary tabular-nums">{money(data.total)}</strong>
      {paid && <p className="text-muted-foreground">Paystack test payment · {displayDate(data.receipt.date)}</p>}
      {review && <p>Contact the store with your order reference for a payment review.</p>}
      {pending && <p>Check the latest status from Paystack or continue your payment.</p>}
    </div>
    <div className="rounded-xl border border-border p-[clamp(1rem,3vw,1.8rem)] [&_h2]:mb-2 [&_h2]:text-2xl [&_h2]:font-bold"><Summary lines={data.lines} total={data.total} />
      <Reference label="Order reference" value={data.reference} />
      {paid && <Reference label="Payment reference" value={data.receipt.reference} />}
      <div className="mt-3 grid gap-1 border-t border-border pt-3 text-sm [&>span]:text-muted-foreground [&>div]:flex [&>div]:items-center [&>div]:justify-between [&>div]:gap-2 [&_code]:wrap-anywhere [&_p]:wrap-anywhere"><span>Delivery address</span><p>{data.address}</p></div>
    </div>
    {pending && <Button asChild variant="outline" className="w-full mt-4"><a href={"/payments/return/?reference=" + latest.reference}>Check payment status</a></Button>}
    {data.canPay && <form className="grid content-start gap-4 [&_label]:grid [&_label]:gap-2 [&_label]:font-semibold [&_input]:w-full [&_textarea]:w-full [&_input]:font-normal [&_textarea]:font-normal mt-6" method="post" action={orderUrl(data.reference) + "pay/"}>
      <input type="hidden" name="csrfmiddlewaretoken" value={csrf} />
      <label>Payment email<Input type="email" autoComplete="email" name="email" required maxLength={254} defaultValue={latest?.email || user?.email} /></label>
      <Errors errors={data.errors} name="email" />
      <Button type="submit" size="lg">{pending ? "Continue payment" : failed ? "Retry payment" : "Pay " + money(data.total) + " with Paystack"}</Button>
      <p className="mt-2.5 text-center text-sm text-muted-foreground">Use Paystack test details.</p></form>}
    <Button asChild className="w-full mt-5" variant={paid ? "default" : "outline"}><Link to="/orders/">View orders</Link></Button>
  </section>;
}
