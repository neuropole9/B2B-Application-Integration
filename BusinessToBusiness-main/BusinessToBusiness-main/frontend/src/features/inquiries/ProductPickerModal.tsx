import { useMemo, useState } from "react";
import { Lightbulb, Search } from "lucide-react";
import {
  Button,
  Empty,
  Modal,
  ProductImage,
  Status,
} from "../../components/UI";
import type { Product, Workspace } from "../../types";
import type { WizardData, WizardRequirement } from "./inquiryWizard.types";

type Scope = "room" | "same" | "floor" | "selected";
type WizardRoom = WizardData["floors"][number]["rooms"][number];
type Props = {
  open: boolean;
  onClose: () => void;
  products: Product[];
  application: Workspace;
  data: WizardData;
  floorIndex: number;
  roomIndex: number;
  onApply: (targets: Array<[number, number]>, req: WizardRequirement) => void;
};

const readableSpecValue = (value: unknown): string => {
  if (value == null) return "";
  if (Array.isArray(value))
    return value.map(readableSpecValue).filter(Boolean).join(", ");
  if (typeof value === "object")
    return Object.values(value as Record<string, unknown>)
      .map(readableSpecValue)
      .filter(Boolean)
      .join(", ");
  return String(value);
};

const orderedRooms = (rooms: WizardRoom[]) => {
  const result: Array<{
    room: WizardRoom;
    depth: number;
    parentName: string;
  }> = [];
  const added = new Set<string>();

  const append = (room: WizardRoom, depth: number, parentName = "") => {
    if (added.has(room.key)) return;
    added.add(room.key);
    result.push({ room, depth, parentName });
    rooms
      .filter((child) => child.parent_key === room.key)
      .forEach((child) => append(child, depth + 1, room.name));
  };

  rooms
    .filter(
      (room) =>
        !room.parent_key ||
        !rooms.some((candidate) => candidate.key === room.parent_key),
    )
    .forEach((room) => append(room, 0));
  rooms.forEach((room) => append(room, 0));
  return result;
};

export default function ProductPickerModal({
  open,
  onClose,
  products,
  application,
  data,
  floorIndex,
  roomIndex,
  onApply,
}: Props) {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [family,setFamily]=useState("");
  const [model,setModel]=useState("");
  const [selected, setSelected] = useState("");
  const [qty, setQty] = useState(1);
  const [notes, setNotes] = useState("");
  const [scope, setScope] = useState<Scope>("room");
  const [selectedRooms, setSelectedRooms] = useState<string[]>([]);
  const isolatedProducts = useMemo(
    () => products.filter((p) => p.workspace === application),
    [products, application],
  );
  const cats = useMemo(
    () => Array.from(new Set(isolatedProducts.map((p) => p.category))).sort(),
    [isolatedProducts],
  );
  const families = useMemo(() => {
    const grouped = new Map<string, { id: string; name: string; products: Product[] }>();
    for (const item of isolatedProducts.filter((p) => !category || p.category === category)) {
      const id = item.family_id || `product:${item.id}`;
      const group = grouped.get(id) || { id, name: item.family_name || item.name, products: [] };
      group.products.push(item);
      grouped.set(id, group);
    }
    const term = q.trim().toLowerCase();
    return [...grouped.values()].filter((group) => !term || `${group.name} ${group.products.map((p) => `${p.name} ${p.sku} ${p.model_number || ""} ${p.brand}`).join(" ")}`.toLowerCase().includes(term));
  }, [isolatedProducts, category, q]);
  const shown = isolatedProducts.filter(
    (p) =>
      (!category || p.category === category) &&
      (!family || p.family_id === family || `product:${p.id}` === family) && (!model || p.product_model_id === model) &&
      (!q ||
        `${p.name} ${p.sku} ${p.model_number || ""} ${p.variant_name || ""} ${p.brand}`
          .toLowerCase()
          .includes(q.toLowerCase())),
  );
  const room = data.floors[floorIndex]?.rooms[roomIndex];
  const product = isolatedProducts.find((item) => item.id === selected);
  const targets = (): Array<[number, number]> => {
    if (scope === "floor")
      return data.floors[floorIndex].rooms.map((_, ri) => [floorIndex, ri]);
    if (scope === "same")
      return data.floors.flatMap(
        (f, fi) =>
          f.rooms
            .map((r, ri) =>
              r.name.trim().toLowerCase() === room.name.trim().toLowerCase()
                ? ([fi, ri] as [number, number])
                : null,
            )
            .filter(Boolean) as Array<[number, number]>,
      );
    if (scope === "selected")
      return data.floors.flatMap(
        (f, fi) =>
          f.rooms
            .map((r, ri) =>
              selectedRooms.includes(r.key)
                ? ([fi, ri] as [number, number])
                : null,
            )
            .filter(Boolean) as Array<[number, number]>,
      );
    return [[floorIndex, roomIndex]];
  };
  const reset = () => {
    setFamily("");
    setModel("");
    setSelected("");
    setQty(1);
    setNotes("");
    setScope("room");
    setSelectedRooms([]);
  };
  const close = () => {
    reset();
    onClose();
  };
  const apply = () => {
    if (!product) return;
    onApply(targets(), { product_id: product.id, quantity: qty, notes });
    close();
  };

  return (
    <Modal
      open={open}
      title={
        product
          ? `Preview · ${product.name}`
          : `Choose a Product · ${room?.name || ""}`
      }
      onClose={close}
      className="product-picker-modal"
      footer={
        product ? (
          <>
            <Button variant="secondary" onClick={() => setSelected("")}>
              Back to Catalogue
            </Button>
            <Button variant="danger" onClick={() => setSelected("")}>
              No, Not Suitable
            </Button>
            <Button
              disabled={
                qty <= 0 || (scope === "selected" && !selectedRooms.length)
              }
              onClick={apply}
            >
              Yes, Add Product
            </Button>
          </>
        ) : family ? (
          <><Button variant="secondary" onClick={() => {setFamily("");setModel("")}}>All Product Families</Button><Button variant="secondary" onClick={close}>Cancel</Button></>
        ) : <Button variant="secondary" onClick={close}>Cancel</Button>
      }
    >
      {!product ? (
        <>
          <div className="picker-toolbar">
            <div className="picker-application-lock">
              <Lightbulb size={15} />
              <b>{application}</b>
              <span>
                Inquiry application - other applications are unavailable.
              </span>
            </div>
            <div className="picker-filter-row">
              <label className="picker-search">
                <Search size={17} />
                <input
                  placeholder="Search product, model, SKU, or brand"
                  value={q}
                  onChange={(e) => setQ(e.target.value)}
                />
              </label>
              <select
                aria-label="Product category"
                value={category}
                onChange={(e) => {setCategory(e.target.value);setFamily("");setModel("")}}
              >
                <option value="">All Categories</option>
                {cats.map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
              {family&&<select aria-label="Product model" value={model} onChange={e=>setModel(e.target.value)}><option value="">All Models</option>{Array.from(new Map(isolatedProducts.filter(p=>(!category||p.category===category)&&(!family||p.family_id===family||`product:${p.id}`===family)).filter(p=>p.product_model_id).map(p=>[p.product_model_id,p.model_number||p.product_model_name||p.name])).entries()).map(([id,name])=><option key={id} value={id!}>{name}</option>)}</select>}
            </div>
          </div>
          {!family ? (!families.length ? (
            <Empty text={`No ${application.toLowerCase()} product families match the selected filters.`}/>
          ) : (
            <div className="picker-products">
              {families.map((group) => {const item=group.products[0];return <button type="button" key={group.id} className="picker-product" onClick={() => {setFamily(group.id);setModel("")}}><ProductImage product={item} size={56}/><span className="picker-product-copy"><b>{group.name}</b><small>{item.category} · {item.brand}</small><small>{group.products.length} available product{group.products.length===1?'':'s'}</small></span><span className="linkish">View products</span></button>})}
            </div>
          )) : !shown.length ? (
            <Empty
              text={`No ${application.toLowerCase()} products match the selected filters.`}
            />
          ) : (
            <div className="picker-products">
              {shown.filter((item)=>item.family_id===family||`product:${item.id}`===family).map((item) => (
                <button
                  type="button"
                  key={item.id}
                  className="picker-product"
                  onClick={() => setSelected(item.id)}
                >
                  <ProductImage product={item} size={56} />
                  <span className="picker-product-copy">
                    <b>{item.family_name || item.name}</b>
                    <small>
                      {item.variant_name || item.name}
                      {item.model_number ? ` · ${item.model_number}` : ""}
                    </small>
                    <small>
                      {item.category} · {item.sku}
                    </small>
                    <small>
                      {Object.entries(item.specs || {})
                        .map(([key, value]) => [
                          key.replaceAll("_", " "),
                          readableSpecValue(value),
                        ])
                        .filter(([, value]) => value)
                        .slice(0, 3)
                        .map(([key, value]) => `${key}: ${value}`)
                        .join(" · ")}
                    </small>
                  </span>
                  <span className="picker-product-meta">
                    <span
                      className={`system-chip ${item.workspace.toLowerCase()}`}
                    >
                      {item.workspace}
                    </span>
                    <span
                      className={`stock-chip ${item.available > 0 ? "available" : "unavailable"}`}
                    >
                      {item.available > 0
                        ? `${item.available} ${item.unit} available`
                        : "Out of stock"}
                    </span>
                  </span>
                </button>
              ))}
            </div>
          )}
        </>
      ) : (
        <div className="picker-preview">
          <div className="proposal-preview">
            <ProductImage product={product} size={230} />
            <div>
              <span
                className={`system-chip ${product.workspace.toLowerCase()}`}
              >
                {product.workspace}
              </span>
              <h2>{product.name}</h2>
              <h3>{product.variant_name || product.sku}</h3>
              <p>
                {product.description ||
                  "No product description has been recorded."}
              </p>
              <dl className="info-list">
                <div>
                  <dt>SKU</dt>
                  <dd>{product.sku}</dd>
                </div>
                <div>
                  <dt>Category</dt>
                  <dd>{product.category}</dd>
                </div>
                <div>
                  <dt>Availability</dt>
                  <dd>
                    <Status value={product.stock_status} />
                  </dd>
                </div>
              </dl>
            </div>
          </div>
          <div className="suitability-question">
            <Lightbulb size={23} />
            <div>
              <h3>Does this product suit this room?</h3>
              <p>
                Review the exact variant, then choose Yes to add it. Choosing No
                returns to the catalogue without changing the room.
              </p>
            </div>
          </div>
          <div className="picker-config">
            <label>
              Quantity
              <input
                type="number"
                min="1"
                value={qty}
                onChange={(e) => setQty(Math.max(1, Number(e.target.value)))}
              />
            </label>
            <label>
              Apply To
              <select
                value={scope}
                onChange={(e) => setScope(e.target.value as Scope)}
              >
                <option value="room">This Room</option>
                <option value="same">Same Room Across Floors</option>
                <option value="floor">Entire Floor</option>
                <option value="selected">Selected Rooms</option>
              </select>
            </label>
            <label>
              Placement Notes
              <input
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Optional placement note"
              />
            </label>
          </div>
          {scope === "selected" && (
            <div className="selected-room-groups">
              {data.floors.map((floor) => (
                <section className="selected-room-floor" key={floor.key}>
                  <header className="selected-room-floor-head">
                    <b>{floor.name}</b>
                    <small>
                      {floor.rooms.length} room
                      {floor.rooms.length === 1 ? "" : "s"}
                    </small>
                  </header>
                  <div className="selected-room-list">
                    {orderedRooms(floor.rooms).map(
                      ({ room: targetRoom, depth, parentName }) => (
                        <label
                          className={`selected-room-choice${depth ? " child" : ""}`}
                          key={targetRoom.key}
                          style={{ marginLeft: `${Math.min(depth, 3) * 18}px` }}
                        >
                          <input
                            type="checkbox"
                            checked={selectedRooms.includes(targetRoom.key)}
                            onChange={(event) =>
                              setSelectedRooms((current) =>
                                event.target.checked
                                  ? [...current, targetRoom.key]
                                  : current.filter(
                                      (key) => key !== targetRoom.key,
                                    ),
                              )
                            }
                          />
                          <span className="selected-room-choice-copy">
                            {depth > 0 && (
                              <small>Inside {parentName}</small>
                            )}
                            <b>{targetRoom.name}</b>
                          </span>
                        </label>
                      ),
                    )}
                  </div>
                </section>
              ))}
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}
