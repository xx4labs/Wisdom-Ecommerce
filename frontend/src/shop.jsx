import { useState } from "react";
import { ArrowRight, Search, ShoppingBag, SlidersHorizontal, X } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";
import { Button } from "./components/ui/button";
import { Input } from "./components/ui/input";
import { BackLink, Empty, ProductPhoto } from "./common";
import { money, productUrl, useStore } from "./store";

function AddButton({ product }) {
  const { mutateCart, busy } = useStore();
  return <Button className="w-full transition-none hover:bg-[#0d3b28]" disabled={busy || !product.stock}
    onClick={() => mutateCart(product.id, "add", true)}>
    <ShoppingBag />{product.stock ? "Add to cart" : "Out of stock"}
  </Button>;
}

export function Catalogue({ data }) {
  const navigate = useNavigate();
  const filtered = Boolean(data.query || data.category);
  const [showFilters, setShowFilters] = useState(filtered);

  function filter(event) {
    event.preventDefault();
    const fields = new FormData(event.currentTarget);
    const params = new URLSearchParams();
    for (const [key, value] of fields) if (value.trim()) params.set(key, value.trim());
    navigate({ pathname: "/", search: params.toString(), hash: "#catalogue" });
  }
  return <>
    {!filtered && <section className="relative isolate mt-6 flex min-h-[clamp(320px,33vw,440px)] items-center overflow-hidden rounded-[14px] bg-[#c1cdbb] max-[700px]:min-h-[230px] [&_h1]:text-[clamp(3rem,5.6vw,5.4rem)] [&_h1]:leading-none [&_h1]:font-bold [&_h1]:tracking-[-.072em] [&_h1]:text-[#123b29] max-[700px]:[&_h1]:text-[clamp(1.9rem,6vw,3rem)] max-[420px]:[&_h1]:text-[clamp(1.55rem,6.6vw,1.8rem)] [&_p]:my-5 [&_p]:max-w-sm max-[700px]:[&_p]:my-3 max-[700px]:[&_p]:text-sm" aria-labelledby="hero-title">
      <img alt="" src={import.meta.env.BASE_URL + "headphones.webp"} className="absolute inset-y-0 right-0 -z-10 h-full w-3/5 object-cover mask-l-from-80% max-[700px]:w-[54%] max-[420px]:w-[48%] max-[355px]:w-[44%]" fetchPriority="high" />
      <div className="max-w-[53%] p-[clamp(1.6rem,4.2vw,4rem)] max-[700px]:max-w-[58%] max-[700px]:p-5 max-[420px]:p-4 max-[355px]:max-w-[64%]"><h1 id="hero-title">Everyday tech.<br />Well chosen.</h1>
        <p>Audio, charging essentials and gear for your daily commute.</p>
        <Button asChild size="lg"><a href="#catalogue">Shop essentials <ArrowRight /></a></Button>
      </div>
    </section>}
    <section id="catalogue" className="scroll-m-4 py-[clamp(1.8rem,4vw,3.8rem)]">
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3 max-[700px]:items-center [&_h1]:text-[clamp(1.7rem,3vw,2.35rem)] [&_h2]:text-[clamp(1.7rem,3vw,2.35rem)] [&_h1]:font-bold [&_h2]:font-bold [&_h2]:tracking-tight">
        {filtered ? <h1>Shop essentials</h1> : <h2>Shop essentials</h2>}
        <Button className="hidden max-[700px]:inline-flex" variant="ghost" aria-controls="shop-filters" aria-expanded={showFilters} onClick={() => setShowFilters(!showFilters)}><SlidersHorizontal /> Filters</Button>
        <form id="shop-filters" key={data.query + "/" + data.category} className={`flex-wrap items-center gap-1.5 max-[700px]:w-full [&_select]:h-9 [&_select]:py-0 [&_select]:text-sm ${showFilters ? "flex" : "hidden min-[701px]:flex"}`} onSubmit={filter} role="search">
          <label className="relative max-[700px]:min-w-24 max-[700px]:flex-1 [&_svg]:absolute [&_svg]:top-2.5 [&_svg]:left-2 [&_svg]:text-muted-foreground [&_input]:max-w-52 max-[700px]:[&_input]:max-w-none"><Search size={16} /><span className="sr-only">Search products</span>
            <Input className="pl-8" type="search" name="q" maxLength={100} defaultValue={data.query} placeholder="Search products" />
          </label>
          <label htmlFor="shop-category" className="sr-only">Category</label><select id="shop-category" name="category" defaultValue={data.category}>
            <option value="">All categories</option>{data.categories.map(c => <option key={c}>{c}</option>)}
          </select>
          <Button variant="outline" type="submit">Filter</Button>
          {filtered && <Button asChild variant="ghost" size="icon"><Link aria-label="Clear filters" to="/#catalogue"><X /></Link></Button>}
        </form>
      </div>
      {data.products.length ? <div className="grid grid-cols-[repeat(auto-fill,minmax(min(100%,245px),1fr))] gap-[clamp(.8rem,1.7vw,1.5rem)] max-[700px]:grid-cols-2">{data.products.map(p =>
        <article className="flex min-w-0 flex-col [&_h3]:mt-3 [&_h3]:mb-1.5 [&_h3]:text-[clamp(.98rem,1.3vw,1.18rem)] [&_h3]:leading-tight [&_h3]:font-semibold [&_h3_a:hover]:underline" key={p.id}>
          <Link className="block aspect-[1.35] overflow-hidden rounded-lg bg-[#edf1ec] [&>*]:size-full [&>img]:object-cover" to={productUrl(p.slug)} aria-label={p.name}><ProductPhoto image={p.image} name="" /></Link>
          <h3><Link to={productUrl(p.slug)}>{p.name}</Link></h3>
          <div className="mt-auto grid gap-2.5 [&_strong]:text-xl [&_strong]:font-bold [&_strong]:tracking-tight [&_strong]:text-primary [&_strong]:tabular-nums"><strong>{money(p.price)}</strong><AddButton product={p} /></div>
        </article>)}</div> : <Empty title="No matching products" action="Clear filters">Try a different name or category.</Empty>}
    </section>
  </>;
}

export function Product({ data: p }) {
  return <section className="py-[clamp(1.7rem,4vw,3.8rem)] [&_h1]:mb-6 [&_h1]:text-[clamp(2rem,4vw,3.15rem)] [&_h1]:font-bold [&_h1]:leading-tight [&_h1]:tracking-tight"><BackLink /><div className="grid items-start gap-[clamp(2rem,6vw,5rem)] min-[701px]:grid-cols-[1.1fr_1fr] max-[700px]:gap-6">
    <ProductPhoto className="aspect-[1.25] w-full rounded-lg bg-[#edf1ec] object-cover" image={p.image} name={p.name} />
    <div className="self-center [&_button]:max-w-[22rem]"><p className="text-muted-foreground">{p.category}</p><h1>{p.name}</h1>
      <p className="mb-4 text-3xl font-bold tracking-tight text-primary tabular-nums">{money(p.price)}</p><p>{p.description}</p>
      <p className="my-4 text-sm">{p.stock ? p.stock + " available" : "Out of stock"}</p><AddButton product={p} /></div>
  </div></section>;
}
