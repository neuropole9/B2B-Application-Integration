
import {
  useEffect,
  useState,
  type ChangeEvent,
  type CSSProperties,
} from "react";

import {useAuth} from '../../b2bSession';

import {
  Plus,
  Trash2,
  Copy,
  ArrowUp,
  ArrowDown,
  ImagePlus,
  X,
  Lightbulb,
} from "lucide-react";

import {
  createLightingProduct,
  calculateLightingProductTotal,
  type LightingProduct,
  type LightingSpecification,
} from "./types";

type Props = {
  products: LightingProduct[];
  onChange: (products: LightingProduct[]) => void;
};

type ImageField = "image_1" | "image_2";

const MAX_IMAGE_SIZE = 2 * 1024 * 1024;

const API_BASE = (
  import.meta.env.VITE_API_BASE_URL ||
  "http://127.0.0.1:8002"
).replace(/\/$/, "");

const IMAGE_API = `${API_BASE}/api/lighting-quotations/images`;

const inputStyle: CSSProperties = {
  width: "100%",
  padding: "10px 12px",
  border: "1px solid #dce4ef",
  borderRadius: 8,
  background: "#fff",
  color: "#243247",
  boxSizing: "border-box",
  font: "inherit",
};

const actionStyle: CSSProperties = {
  padding: "9px 12px",
  border: "1px solid #dce4ef",
  borderRadius: 8,
  background: "#fff",
  color: "#243247",
  cursor: "pointer",
  display: "inline-flex",
  alignItems: "center",
  justifyContent: "center",
  gap: 7,
};

const primaryStyle: CSSProperties = {
  ...actionStyle,
  background: "#183f76",
  borderColor: "#183f76",
  color: "#fff",
};

const money = (value: number) =>
  "₹" +
  value.toLocaleString("en-IN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

const normalizeOrder = (items: LightingProduct[]) =>
  items.map((item, index) => ({
    ...item,
    display_order: index + 1,
  }));

type GetToken = () => Promise<string | null>;

async function readApiError(
  response: Response
): Promise<string> {
  try {
    const body = await response.json();

    if (typeof body.detail === "string") {
      return body.detail;
    }

    if (Array.isArray(body.detail)) {
      return body.detail
        .map(
          (item: { msg?: string }) =>
            item.msg ?? "Validation failed"
        )
        .join("; ");
    }
  } catch {
    // Use a generic error if the server
    // did not return valid JSON.
  }

  return `Image request failed (${response.status}).`;
}

async function uploadProductImage(
  file: File,
  getToken: GetToken
): Promise<string> {
  const token = await getToken();

  if (!token) {
    throw new Error(
      "Please sign in before uploading images."
    );
  }

  const form = new FormData();
  form.append("file", file);

  const response = await fetch(IMAGE_API, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
    },
    body: form,
  });

  if (!response.ok) {
    throw new Error(
      await readApiError(response)
    );
  }

  const data = (await response.json()) as {
    reference?: string;
  };

  if (
    !data.reference ||
    !data.reference.startsWith("lighting/")
  ) {
    throw new Error(
      "Server did not return a valid image reference."
    );
  }

  return data.reference;
}

function getImageEndpoint(
  reference: string
): string {
  const prefix = "lighting/products/";

  if (!reference.startsWith(prefix)) {
    throw new Error(
      "Unsupported stored image reference."
    );
  }

  const relative = reference.slice(prefix.length);
  const parts = relative.split("/");

  if (parts.length !== 2) {
    throw new Error(
      "Invalid stored image reference."
    );
  }

  const [owner, filename] = parts;

  if (
    !/^[a-f0-9]{64}$/.test(owner) ||
    !/^[a-f0-9]{32}\.png$/.test(filename)
  ) {
    throw new Error(
      "Invalid stored image reference."
    );
  }

  return (
    `${IMAGE_API}/` +
    `${encodeURIComponent(owner)}/` +
    encodeURIComponent(filename)
  );
}

type SecureProductImageProps = {
  reference: string;
  alt: string;
  getToken: GetToken;
};

function SecureProductImage({
  reference,
  alt,
  getToken,
}: SecureProductImageProps) {
  const [imageUrl, setImageUrl] = useState<string | null>(
    null
  );
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const controller = new AbortController();
    let objectUrl: string | null = null;
    let cancelled = false;

    async function loadImage() {
      setLoading(true);
      setError("");
      setImageUrl(null);

      try {
        // Compatibility for older, unsaved previews.
        if (reference.startsWith("data:image/")) {
          if (!cancelled) {
            setImageUrl(reference);
          }
          return;
        }

        const token = await getToken();

        if (!token) {
          throw new Error(
            "Please sign in to view this image."
          );
        }

        const response = await fetch(
          getImageEndpoint(reference),
          {
            headers: {
              Authorization: `Bearer ${token}`,
            },
            signal: controller.signal,
          }
        );

        if (!response.ok) {
          throw new Error(
            await readApiError(response)
          );
        }

        const blob = await response.blob();

        if (cancelled) {
          return;
        }

        objectUrl = URL.createObjectURL(blob);
        setImageUrl(objectUrl);
      } catch (reason) {
        if (!cancelled) {
          setError(
            reason instanceof Error
              ? reason.message
              : "Unable to load image."
          );
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void loadImage();

    return () => {
      cancelled = true;
      controller.abort();

      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
    };
  }, [reference, getToken]);

  if (loading) {
    return (
      <span
        style={{
          fontSize: 12,
          color: "#64748b",
        }}
      >
        Loading image...
      </span>
    );
  }

  if (error) {
    return (
      <span
        role="alert"
        style={{
          color: "#be123c",
          fontSize: 12,
          textAlign: "center",
          padding: 12,
        }}
      >
        {error}
      </span>
    );
  }

  if (!imageUrl) {
    return <ImagePlus size={36} color="#94a3b8" />;
  }

  return (
    <img
      src={imageUrl}
      alt={alt}
      style={{
        width: "100%",
        height: "100%",
        objectFit: "contain",
      }}
    />
  );
}

export default function LightingProductEditor({
  products,
  onChange,
}: Props) {
  const { getToken } = useAuth();

  const [activeId, setActiveId] = useState<
    string | null
  >(null);

  const [error, setError] = useState("");

  const [uploading, setUploading] = useState<
    string | null
  >(null);

  const activeProduct =
    products.find(
      (product) => product.id === activeId
    ) ??
    products[0] ??
    null;

  const updateProduct = (
    productId: string,
    patch: Partial<LightingProduct>
  ) => {
    onChange(
      products.map((product) =>
        product.id === productId
          ? { ...product, ...patch }
          : product
      )
    );
  };

  const addProduct = () => {
    const product = createLightingProduct(
      products.length + 1
    );

    onChange([...products, product]);
    setActiveId(product.id);
    setError("");
  };

  const duplicateProduct = (
    product: LightingProduct
  ) => {
    const duplicate: LightingProduct = {
      ...product,
      id: crypto.randomUUID(),
      product_name: product.product_name
        ? `${product.product_name} - Copy`
        : "Copied Lighting Product",
      specifications: product.specifications.map(
        (spec) => ({
          ...spec,
          id: crypto.randomUUID(),
        })
      ),
      display_order: products.length + 1,
      boq_values: {
        ...(product.boq_values ?? {}),
      },
    };

    onChange([...products, duplicate]);
    setActiveId(duplicate.id);
  };

  const removeProduct = (
    productId: string
  ) => {
    if (
      !window.confirm(
        "Delete this lighting product?"
      )
    ) {
      return;
    }

    const remaining = normalizeOrder(
      products.filter(
        (product) => product.id !== productId
      )
    );

    onChange(remaining);

    if (activeId === productId) {
      setActiveId(
        remaining[0]?.id ?? null
      );
    }
  };

  const moveProduct = (
    productId: string,
    direction: -1 | 1
  ) => {
    const index = products.findIndex(
      (product) => product.id === productId
    );

    const target = index + direction;

    if (
      index < 0 ||
      target < 0 ||
      target >= products.length
    ) {
      return;
    }

    const updated = [...products];

    [updated[index], updated[target]] = [
      updated[target],
      updated[index],
    ];

    onChange(
      normalizeOrder(updated)
    );
  };

  const updateSpecification = (
    product: LightingProduct,
    specId: string,
    patch: Partial<LightingSpecification>
  ) => {
    updateProduct(product.id, {
      specifications:
        product.specifications.map((spec) =>
          spec.id === specId
            ? { ...spec, ...patch }
            : spec
        ),
    });
  };

  const addSpecification = (
    product: LightingProduct
  ) => {
    updateProduct(product.id, {
      specifications: [
        ...product.specifications,
        {
          id: crypto.randomUUID(),
          heading: "",
          value: "",
        },
      ],
    });
  };

  const removeSpecification = (
    product: LightingProduct,
    specId: string
  ) => {
    updateProduct(product.id, {
      specifications:
        product.specifications.filter(
          (spec) => spec.id !== specId
        ),
    });
  };

  const moveSpecification = (
    product: LightingProduct,
    specId: string,
    direction: -1 | 1
  ) => {
    const updated = [
      ...product.specifications,
    ];

    const index = updated.findIndex(
      (spec) => spec.id === specId
    );

    const target = index + direction;

    if (
      index < 0 ||
      target < 0 ||
      target >= updated.length
    ) {
      return;
    }

    [updated[index], updated[target]] = [
      updated[target],
      updated[index],
    ];

    updateProduct(product.id, {
      specifications: updated,
    });
  };

  const uploadImage = async (
    event: ChangeEvent<HTMLInputElement>,
    product: LightingProduct,
    field: ImageField
  ) => {
    const file = event.target.files?.[0];

    event.target.value = "";

    if (!file) {
      return;
    }

    if (
      ![
        "image/jpeg",
        "image/png",
        "image/webp",
      ].includes(file.type)
    ) {
      setError(
        "Only JPG, PNG and WebP images are allowed."
      );
      return;
    }

    if (file.size > MAX_IMAGE_SIZE) {
      setError(
        "Each image must be smaller than 2 MB."
      );
      return;
    }

    const uploadKey = `${product.id}:${field}`;

    if (uploading) {
      return;
    }

    setUploading(uploadKey);
    setError("");

    try {
      const reference = await uploadProductImage(
        file,
        getToken
      );

      // The parent form receives the permanent
      // server reference rather than base64.
      updateProduct(product.id, {
        [field]: reference,
      });
    } catch (reason) {
      setError(
        reason instanceof Error
          ? reason.message
          : "Unable to upload product image."
      );
    } finally {
      setUploading(null);
    }
  };

  return (
    <div
      style={{
        display: "grid",
        gap: 20,
        width: "100%",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <div>
          <h2 style={{ margin: 0 }}>
            Lighting Products
          </h2>

          <p
            style={{
              color: "#64748b",
              marginBottom: 0,
            }}
          >
            Add products and customize their
            technical specifications.
          </p>
        </div>

        <button
          type="button"
          style={primaryStyle}
          onClick={addProduct}
          disabled={Boolean(uploading)}
        >
          <Plus size={16} />
          Add Lighting Product
        </button>
      </div>

      {error && (
        <div
          role="alert"
          style={{
            background: "#fff1f2",
            border: "1px solid #fecdd3",
            color: "#be123c",
            padding: 12,
            borderRadius: 9,
          }}
        >
          {error}
        </div>
      )}

      {products.length === 0 ? (
        <div
          style={{
            padding: 48,
            textAlign: "center",
            border: "1px dashed #cbd5e1",
            borderRadius: 14,
            background: "#fff",
          }}
        >
          <Lightbulb
            size={36}
            color="#64748b"
          />

          <h3>
            No Lighting Products Added
          </h3>

          <p
            style={{
              color: "#64748b",
            }}
          >
            Start by adding your first lighting fixture.
          </p>

          <button
            type="button"
            style={primaryStyle}
            onClick={addProduct}
          >
            <Plus size={16} />
            Add First Product
          </button>
        </div>
      ) : (
        <>
          <div
            style={{
              display: "flex",
              gap: 10,
              flexWrap: "wrap",
            }}
          >
            {products.map(
              (product, index) => (
                <button
                  key={product.id}
                  type="button"
                  onClick={() =>
                    setActiveId(product.id)
                  }
                  style={
                    activeProduct?.id === product.id
                      ? primaryStyle
                      : actionStyle
                  }
                >
                  Product {index + 1}
                  {product.model_number
                    ? ` - ${product.model_number}`
                    : ""}
                </button>
              )
            )}
          </div>

          {activeProduct && (
            <section
              style={{
                background: "#fff",
                border: "1px solid #e2e8f0",
                borderRadius: 14,
                padding: 24,
                display: "grid",
                gap: 24,
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  gap: 10,
                  flexWrap: "wrap",
                }}
              >
                <h3 style={{ margin: 0 }}>
                  Product{" "}
                  {activeProduct.display_order}
                </h3>

                <div
                  style={{
                    display: "flex",
                    flexWrap: "wrap",
                    gap: 8,
                  }}
                >
                  <button
                    type="button"
                    style={actionStyle}
                    disabled={
                      Boolean(uploading) ||
                      products[0]?.id === activeProduct.id
                    }
                    onClick={() =>
                      moveProduct(
                        activeProduct.id,
                        -1
                      )
                    }
                  >
                    <ArrowUp size={15} />
                    Move Up
                  </button>

                  <button
                    type="button"
                    style={actionStyle}
                    disabled={
                      Boolean(uploading) ||
                      products[
                        products.length - 1
                      ]?.id === activeProduct.id
                    }
                    onClick={() =>
                      moveProduct(
                        activeProduct.id,
                        1
                      )
                    }
                  >
                    <ArrowDown size={15} />
                    Move Down
                  </button>

                  <button
                    type="button"
                    style={actionStyle}
                    disabled={Boolean(uploading)}
                    onClick={() =>
                      duplicateProduct(activeProduct)
                    }
                  >
                    <Copy size={15} />
                    Duplicate
                  </button>

                  <button
                    type="button"
                    style={{
                      ...actionStyle,
                      color: "#be123c",
                    }}
                    disabled={Boolean(uploading)}
                    onClick={() =>
                      removeProduct(activeProduct.id)
                    }
                  >
                    <Trash2 size={15} />
                    Delete
                  </button>
                </div>
              </div>

              <div
                style={{
                  display: "grid",
                  gridTemplateColumns:
                    "repeat(auto-fit, minmax(220px, 1fr))",
                  gap: 16,
                }}
              >
                <label>
                  <strong>
                    Product Name
                  </strong>

                  <input
                    style={{
                      ...inputStyle,
                      marginTop: 8,
                    }}
                    value={
                      activeProduct.product_name
                    }
                    placeholder="e.g. Recessed COB Light"
                    onChange={(event) =>
                      updateProduct(
                        activeProduct.id,
                        {
                          product_name:
                            event.target.value,
                        }
                      )
                    }
                  />
                </label>

                <label>
                  <strong>
                    Model Number
                  </strong>

                  <input
                    style={{
                      ...inputStyle,
                      marginTop: 8,
                    }}
                    value={
                      activeProduct.model_number
                    }
                    placeholder="e.g. CA1"
                    onChange={(event) => {
                      const value =
                        event.target.value;

                      updateProduct(
                        activeProduct.id,
                        {
                          model_number: value,
                          specifications:
                            activeProduct.specifications.map(
                              (spec) =>
                                spec.heading
                                  .trim()
                                  .toLowerCase() ===
                                "model no"
                                  ? {
                                      ...spec,
                                      value,
                                    }
                                  : spec
                            ),
                        }
                      );
                    }}
                  />
                </label>
              </div>

              {/* PRODUCT IMAGES */}

              <div>
                <h3>
                  Product Images
                </h3>

                <p
                  style={{
                    fontSize: 13,
                    color: "#64748b",
                  }}
                >
                  Upload two images. Images are
                  saved to private server storage
                  and included in the quotation PDF.
                </p>

                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns:
                      "repeat(auto-fit, minmax(200px, 1fr))",
                    gap: 16,
                  }}
                >
                  {(
                    [
                      "image_1",
                      "image_2",
                    ] as const
                  ).map(
                    (field, index) => {
                      const uploadKey =
                        `${activeProduct.id}:${field}`;

                      const busy =
                        uploading === uploadKey;

                      return (
                        <div
                          key={field}
                          style={{
                            border:
                              "1px solid #dce4ef",
                            borderRadius: 12,
                            padding: 12,
                          }}
                        >
                          <strong>
                            Image {index + 1}
                          </strong>

                          <div
                            style={{
                              marginTop: 12,
                              height: 200,
                              display: "flex",
                              justifyContent: "center",
                              alignItems: "center",
                              background: "#f8fafc",
                              borderRadius: 10,
                              overflow: "hidden",
                            }}
                          >
                            {busy ? (
                              <span
                                style={{
                                  color: "#183f76",
                                  fontSize: 13,
                                }}
                              >
                                Uploading image...
                              </span>
                            ) : activeProduct[
                                field
                              ] ? (
                              <SecureProductImage
                                reference={
                                  activeProduct[
                                    field
                                  ]!
                                }
                                alt={
                                  `${activeProduct.product_name || "Product"} image ${index + 1}`
                                }
                                getToken={
                                  getToken
                                }
                              />
                            ) : (
                              <ImagePlus
                                size={40}
                                color="#94a3b8"
                              />
                            )}
                          </div>

                          <div
                            style={{
                              display: "flex",
                              gap: 8,
                              marginTop: 12,
                              alignItems: "center",
                            }}
                          >
                            <label
                              style={{
                                ...actionStyle,
                                position:
                                  "relative",
                                overflow:
                                  "hidden",
                                flex: 1,
                                opacity:
                                  uploading
                                    ? 0.6
                                    : 1,
                              }}
                            >
                              <ImagePlus size={15} />
                              {busy
                                ? "Uploading..."
                                : "Upload"}

                              <input
                                type="file"
                                accept="image/png,image/jpeg,image/webp"
                                aria-label={
                                  `Upload product image ${index + 1}`
                                }
                                disabled={
                                  Boolean(uploading)
                                }
                                onChange={(
                                  event
                                ) =>
                                  void uploadImage(
                                    event,
                                    activeProduct,
                                    field
                                  )
                                }
                                style={{
                                  position:
                                    "absolute",
                                  inset: 0,
                                  opacity: 0,
                                  cursor:
                                    "pointer",
                                  width:
                                    "100%",
                                  height:
                                    "100%",
                                }}
                              />
                            </label>

                            {activeProduct[
                              field
                            ] && (
                              <button
                                type="button"
                                aria-label={
                                  `Remove image ${index + 1}`
                                }
                                style={actionStyle}
                                disabled={
                                  Boolean(uploading)
                                }
                                onClick={() =>
                                  updateProduct(
                                    activeProduct.id,
                                    {
                                      [field]:
                                        null,
                                    }
                                  )
                                }
                              >
                                <X size={16} />
                              </button>
                            )}
                          </div>
                        </div>
                      );
                    }
                  )}
                </div>
              </div>

              {/* TECHNICAL SPECIFICATIONS */}

              <div>
                <div
                  style={{
                    display: "flex",
                    justifyContent:
                      "space-between",
                    alignItems: "center",
                    gap: 12,
                    flexWrap: "wrap",
                  }}
                >
                  <div>
                    <h3
                      style={{
                        marginBottom: 5,
                      }}
                    >
                      Technical Specifications
                    </h3>

                    <span
                      style={{
                        fontSize: 13,
                        color: "#64748b",
                      }}
                    >
                      {
                        activeProduct.specifications
                          .length
                      }{" "}
                      specifications
                    </span>
                  </div>

                  <button
                    type="button"
                    style={primaryStyle}
                    onClick={() =>
                      addSpecification(
                        activeProduct
                      )
                    }
                  >
                    <Plus size={15} />
                    Add Heading
                  </button>
                </div>

                <div
                  style={{
                    display: "grid",
                    gap: 10,
                    marginTop: 18,
                  }}
                >
                  {activeProduct.specifications.map(
                    (spec, index) => (
                      <div
                        key={spec.id}
                        style={{
                          display:
                            "grid",
                          gridTemplateColumns:
                            "minmax(0, 1fr) minmax(0, 1.6fr) auto",
                          gap: 10,
                          alignItems:
                            "start",
                        }}
                      >
                        <input
                          style={inputStyle}
                          value={
                            spec.heading
                          }
                          placeholder="Specification heading"
                          aria-label={
                            `Heading ${index + 1}`
                          }
                          onChange={(
                            event
                          ) =>
                            updateSpecification(
                              activeProduct,
                              spec.id,
                              {
                                heading:
                                  event.target.value,
                              }
                            )
                          }
                        />

                        <textarea
                          style={{
                            ...inputStyle,
                            minHeight: 42,
                            resize:
                              "vertical",
                          }}
                          rows={1}
                          value={
                            spec.value
                          }
                          placeholder="Enter specification value"
                          aria-label={
                            `Value ${index + 1}`
                          }
                          onChange={(
                            event
                          ) =>
                            updateSpecification(
                              activeProduct,
                              spec.id,
                              {
                                value:
                                  event.target.value,
                              }
                            )
                          }
                        />

                        <div
                          style={{
                            display:
                              "flex",
                            gap: 4,
                          }}
                        >
                          <button
                            type="button"
                            title="Move up"
                            aria-label={
                              `Move specification ${index + 1} up`
                            }
                            style={
                              actionStyle
                            }
                            disabled={
                              index === 0
                            }
                            onClick={() =>
                              moveSpecification(
                                activeProduct,
                                spec.id,
                                -1
                              )
                            }
                          >
                            <ArrowUp
                              size={14}
                            />
                          </button>

                          <button
                            type="button"
                            title="Move down"
                            aria-label={
                              `Move specification ${index + 1} down`
                            }
                            style={
                              actionStyle
                            }
                            disabled={
                              index ===
                              activeProduct
                                .specifications
                                .length -
                                1
                            }
                            onClick={() =>
                              moveSpecification(
                                activeProduct,
                                spec.id,
                                1
                              )
                            }
                          >
                            <ArrowDown
                              size={14}
                            />
                          </button>

                          <button
                            type="button"
                            title="Remove heading"
                            aria-label={
                              `Remove specification ${index + 1}`
                            }
                            style={{
                              ...actionStyle,
                              color:
                                "#be123c",
                            }}
                            onClick={() =>
                              removeSpecification(
                                activeProduct,
                                spec.id
                              )
                            }
                          >
                            <Trash2
                              size={14}
                            />
                          </button>
                        </div>
                      </div>
                    )
                  )}
                </div>
              </div>

              {/* PRICING */}

              <div>
                <h3>
                  Product Pricing
                </h3>

                <div
                  style={{
                    display: "grid",
                    gridTemplateColumns:
                      "repeat(auto-fit, minmax(150px, 1fr))",
                    gap: 16,
                  }}
                >
                  <label>
                    <strong>
                      Model
                    </strong>

                    <input
                      style={{
                        ...inputStyle,
                        marginTop: 8,
                      }}
                      value={
                        activeProduct.model_number
                      }
                      readOnly
                    />
                  </label>

                  <label>
                    <strong>
                      Quantity
                    </strong>

                    <input
                      type="number"
                      min={1}
                      step={1}
                      style={{
                        ...inputStyle,
                        marginTop: 8,
                      }}
                      value={
                        activeProduct.quantity
                      }
                      onChange={(
                        event
                      ) =>
                        updateProduct(
                          activeProduct.id,
                          {
                            quantity:
                              Math.max(
                                1,
                                Math.floor(
                                  Number(
                                    event.target.value
                                  ) || 1
                                )
                              ),
                          }
                        )
                      }
                    />
                  </label>

                  <label>
                    <strong>
                      Unit Price (₹)
                    </strong>

                    <input
                      type="number"
                      min={0}
                      step="0.01"
                      style={{
                        ...inputStyle,
                        marginTop: 8,
                      }}
                      value={
                        activeProduct.unit_price
                      }
                      onChange={(
                        event
                      ) =>
                        updateProduct(
                          activeProduct.id,
                          {
                            unit_price:
                              Math.max(
                                0,
                                Number(
                                  event.target.value
                                ) || 0
                              ),
                          }
                        )
                      }
                    />
                  </label>

                  <div
                    style={{
                      padding: 12,
                      background:
                        "#edf3fc",
                      borderRadius: 10,
                    }}
                  >
                    <strong>
                      Total Amount
                    </strong>

                    <div
                      style={{
                        marginTop: 12,
                        fontSize: 20,
                        fontWeight: 700,
                        color:
                          "#183f76",
                      }}
                    >
                      {money(
                        calculateLightingProductTotal(
                          activeProduct
                        )
                      )}
                    </div>
                  </div>
                </div>
              </div>
            </section>
          )}
        </>
      )}
    </div>
  );
}
