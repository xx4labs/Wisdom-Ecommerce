import { Link } from "react-router-dom";
import { Minus, Plus, Trash2 } from "lucide-react";
import { Button } from "./components/ui/button";
import { BackLink, Empty, ProductPhoto } from "./common";
import { money, productUrl, useStore } from "./store";

export function CartLines({ data, close }) {
  const { mutateCart, busy } = useStore();
  if (!data.lines.length && !data.unavailable.length) return <div onClick={event => { if (event.target.closest("a")) close?.(); }}>
    <Empty title="Your cart is empty">Add an item from the catalogue to get started.</Empty></div>;
  return <>
    <ul className="[&_li]:flex [&_li]:items-center [&_li]:gap-3.5 [&_li]:border-b [&_li]:border-border [&_li]:py-4">{data.lines.map(({ product: p, quantity, subtotal }) => <li key={p.id}>
      <ProductPhoto image={p.image} name="" className="aspect-square w-[clamp(48px,9vw,70px)] shrink-0 rounded-lg bg-[#edf1ec] object-cover max-[700px]:w-[52px]" />
      <div className="min-w-0 flex-1 [&_a]:font-semibold [&_a:hover]:underline [&_p]:text-muted-foreground"><Link to={productUrl(p.slug)} onClick={close}>{p.name}</Link>
        <div className="mt-1.5 flex items-center gap-1.5 text-sm">
          <Button aria-label={`Remove one ${p.name}`} size="icon-sm" variant="ghost" disabled={busy} onClick={() => mutateCart(p.id, "subtract")}><Minus /></Button>
          <span>{quantity}</span>
          <Button aria-label={`Add one ${p.name}`} size="icon-sm" variant="ghost" disabled={busy || quantity >= Math.min(99, p.stock)} onClick={() => mutateCart(p.id, "add")}><Plus /></Button>
        </div></div>
      <div className="grid justify-items-end gap-1.5"><strong>{money(subtotal)}</strong>
        <Button variant="ghost" size="icon-sm" aria-label={`Remove ${p.name} from cart`} disabled={busy} onClick={() => mutateCart(p.id, "remove")}><Trash2 /></Button></div>
    </li>)}</ul>
    {data.unavailable.map(id => <div className="flex items-center justify-between gap-3" key={id}>Unavailable product
      <Button disabled={busy} variant="outline" onClick={() => mutateCart(id, "remove")}>Remove</Button></div>)}
    <div className="my-5 flex items-center justify-between gap-3 text-lg [&_strong]:text-2xl [&_strong]:tabular-nums"><span>Subtotal</span><strong>{money(data.total)}</strong></div>
    {data.lines.length > 0 && !data.unavailable.length && <Button asChild className="w-full" size="lg"><Link onClick={close} to="/checkout/">Continue to checkout</Link></Button>}
  </>;
}

export function Cart({ data }) {
  return <section className="py-[clamp(1.7rem,4vw,3.8rem)] [&_h1]:mb-6 [&_h1]:text-[clamp(2rem,4vw,3.15rem)] [&_h1]:font-bold [&_h1]:leading-tight [&_h1]:tracking-tight mx-auto max-w-[43rem]"><BackLink /><h1>Your cart</h1><CartLines data={data} /></section>;
}
