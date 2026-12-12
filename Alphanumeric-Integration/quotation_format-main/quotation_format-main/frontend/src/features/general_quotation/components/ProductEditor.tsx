
import {
  useEffect,
  useMemo,
  useState,
} from "react";

import type {
  ProductLine,
  QuotationColumn,
  QuotationColumnKind,
} from "../types/quotation";

import {
  calculatedColumnValue,
  formatCurrency,
  lineBase,
  normalizeLegacyCostPairs,
  parseNumericValue,
} from "../utils/calculations";


interface Props {
  products: ProductLine[];
  gstEnabled?: boolean;
  columns: QuotationColumn[];
  includeRateInAmount?: boolean;
  onChange: (products: ProductLine[]) => void;
  onColumnsChange: (columns: QuotationColumn[]) => void;
  onIncludeRateInAmountChange?: (include: boolean) => void;
  allowLegacyCostSuggestions?: boolean;
  autoMigrateLegacyCostColumns?: boolean;
}

interface DescriptionEditorState {
  productId: string;
  value: string;
}


type NewColumnType = "customText" | "customNumber" | "unitCostQty";
type ExistingColumnType =
  | "customText"
  | "customNumber"
  | "customCurrency"
  | "unitCost"
  | "totalCost";


const createProduct = (
  gstEnabled = false,
): ProductLine => ({
  id: crypto.randomUUID(),
  modelNumber: "",
  imageDataUrl: "",
  description: "",
  unit: "Nos",
  quantity: 1,
  unitPrice: 0,
  gstRate: gstEnabled ? 18 : 0,
  amount: null,
  customValues: {},
});


const isCustomColumn = (
  column: QuotationColumn,
) => column.kind.startsWith("custom");


const isModelColumn = (
  column: QuotationColumn,
) =>
  column.kind === "modelNumber" ||
  column.kind === "image";


const displayColumnLabel = (
  column: QuotationColumn,
) => column.label || (
  isModelColumn(column) ? "Model Number" :
  column.kind === "unitPrice" ? "Price" :
  column.kind === "amount" ? "Total" : "Column"
);

export default function ProductEditor({
  products,
  gstEnabled = false,
  columns,
  includeRateInAmount = true,
  onChange,
  onColumnsChange,
  onIncludeRateInAmountChange,
  allowLegacyCostSuggestions = true,
  autoMigrateLegacyCostColumns = true,
}: Props) {
  const [
    descriptionEditor,
    setDescriptionEditor,
  ] = useState<DescriptionEditorState | null>(
    null,
  );
  const [newColumnAt, setNewColumnAt] = useState<number | null>(null);
  const [newColumnName, setNewColumnName] = useState("");
  const [newColumnType, setNewColumnType] = useState<NewColumnType>("customText");
  const [newColumnIncluded, setNewColumnIncluded] = useState(false);

  const safeProducts = Array.isArray(products)
    ? products
    : [];

  const sourceColumns = Array.isArray(columns)
    ? columns
    : [];
  const costColumnMigration = useMemo(
    () => normalizeLegacyCostPairs(sourceColumns),
    [sourceColumns],
  );
  const safeColumns = costColumnMigration.columns;
  const effectiveIncludeRateInAmount = costColumnMigration.migrated
    ? false
    : includeRateInAmount;

  useEffect(() => {
    if (!autoMigrateLegacyCostColumns || !costColumnMigration.migrated) return;
    onColumnsChange(costColumnMigration.columns);
    onIncludeRateInAmountChange?.(false);
  }, [
    costColumnMigration,
    autoMigrateLegacyCostColumns,
    onColumnsChange,
    onIncludeRateInAmountChange,
  ]);

  const visibleColumns = safeColumns.filter(
    (column) =>
      column.visible &&
      column.kind !== "gstRate",
  );
  const hasInvalidNumericValues = safeProducts.some(product =>
    safeColumns.some(column =>
      column.kind === "customNumber" ||
      column.kind === "customCurrency" ||
      column.calculationRole === "unitCost"
        ? String(product.customValues?.[column.id] ?? "").trim() !== "" &&
          parseNumericValue(product.customValues?.[column.id]) === undefined
        : false,
    ),
  );


  const updateProduct = (
    id: string,
    patch: Partial<ProductLine>,
  ) => {
    onChange(
      safeProducts.map((product) =>
        product.id === id
          ? {
              ...product,
              ...patch,
            }
          : product,
      ),
    );
  };


  const updateCustomValue = (
    productId: string,
    columnId: string,
    value: string | number,
  ) => {
    onChange(
      safeProducts.map((product) =>
        product.id === productId
          ? {
              ...product,
              customValues: {
                ...product.customValues,
                [columnId]: value,
              },
            }
          : product,
      ),
    );
  };


  const removeProduct = (
    id: string,
  ) => {
    if (safeProducts.length <= 1) {
      return;
    }

    onChange(
      safeProducts.filter(
        (product) =>
          product.id !== id,
      ),
    );
  };


  const updateColumn = (
    id: string,
    patch: Partial<QuotationColumn>,
  ) => {
    onColumnsChange(
      safeColumns.map((column) =>
        column.id === id
          ? {
              ...column,
              ...patch,
            }
          : column,
      ),
    );
  };

  const configureCustomColumn = (
    id: string,
    type: ExistingColumnType,
  ) => {
    const current = safeColumns.find(column => column.id === id);
    if (!current) return;

    const role: QuotationColumn["calculationRole"] = type === "unitCost"
      ? "unitCost"
      : type === "totalCost"
        ? "totalCost"
        : undefined;
    const kind: QuotationColumnKind = type === "customText"
      ? "customText"
      : type === "customNumber"
        ? "customNumber"
        : "customCurrency";
    const wasConfiguredCost = current.calculationType === "unitCostQty";
    const next = safeColumns.map(column => {
      if (column.id === id) {
        if (role) {
          return {
            ...column,
            kind: "customCurrency" as const,
            calculationType: "unitCostQty" as const,
            calculationRole: role,
            linkedColumnId: undefined,
            includeInAmount: role === "totalCost"
              ? (current.calculationRole === "totalCost"
                ? current.includeInAmount
                : true)
              : false,
          };
        }
        return {
          ...column,
          kind,
          calculationType: undefined,
          calculationRole: undefined,
          linkedColumnId: undefined,
          includeInAmount: type === "customText"
            ? false
            : current.calculationType === "unitCostQty"
              ? false
              : current.includeInAmount ?? false,
        };
      }
      if (column.linkedColumnId === id) {
        return { ...column, linkedColumnId: undefined };
      }
      return column;
    });
    onColumnsChange(next);
    if (role && !wasConfiguredCost) onIncludeRateInAmountChange?.(false);
  };

  const linkCostColumns = (id: string, linkedId: string) => {
    const selected = safeColumns.find(column => column.id === id);
    if (!selected || !selected.calculationRole) return;

    const next = safeColumns.map(column => ({ ...column }));
    const current = next.find(column => column.id === id)!;
    const oldLinked = current.linkedColumnId;
    if (oldLinked) {
      const previous = next.find(column => column.id === oldLinked);
      if (previous?.linkedColumnId === id) previous.linkedColumnId = undefined;
    }

    current.linkedColumnId = linkedId || undefined;
    if (linkedId) {
      const linked = next.find(column => column.id === linkedId);
      const expectedRole = current.calculationRole === "unitCost" ? "totalCost" : "unitCost";
      if (!linked || linked.calculationRole !== expectedRole) return;
      if (linked.linkedColumnId) {
        const previous = next.find(column => column.id === linked.linkedColumnId);
        if (previous?.linkedColumnId === linkedId) previous.linkedColumnId = undefined;
      }
      linked.linkedColumnId = id;
    }
    onColumnsChange(next);
  };

  const legacyCostPairSuggestions = (() => {
    if (!allowLegacyCostSuggestions) return [];
    const normalizeBase = (label: string) =>
      label
        .trim()
        .replace(/[_-]+/g, " ")
        .replace(/\s+/g, " ")
        .toLowerCase();
    const unconfiguredCustomColumns = sourceColumns.filter(
      column => isCustomColumn(column) && !column.calculationType,
    );
    const units = unconfiguredCustomColumns.flatMap(column => {
      const match = normalizeBase(displayColumnLabel(column)).match(/^(.+?)\s+unit\s+cost$/);
      return match ? [{ column, base: match[1] }] : [];
    });
    const totals = unconfiguredCustomColumns.flatMap(column => {
      const match = normalizeBase(displayColumnLabel(column)).match(/^(.+?)\s+total\s+cost$/);
      return match ? [{ column, base: match[1] }] : [];
    });
    return units.flatMap(unit => {
      const unitMatches = units.filter(candidate => candidate.base === unit.base);
      const totalMatches = totals.filter(candidate => candidate.base === unit.base);
      return unitMatches.length === 1 && totalMatches.length === 1
        ? [{ unitColumn: unit.column, totalColumn: totalMatches[0].column }]
        : [];
    });
  })();

  const configureSuggestedPair = (unitId: string, totalId: string) => {
    const next = safeColumns.map(column => {
      if (column.id === unitId) {
        return {
          ...column,
          kind: "customCurrency" as const,
          calculationType: "unitCostQty" as const,
          calculationRole: "unitCost" as const,
          linkedColumnId: totalId,
          includeInAmount: false,
        };
      }
      if (column.id === totalId) {
        return {
          ...column,
          kind: "customCurrency" as const,
          calculationType: "unitCostQty" as const,
          calculationRole: "totalCost" as const,
          linkedColumnId: unitId,
          includeInAmount: true,
        };
      }
      return column;
    });
    onColumnsChange(next);
    onIncludeRateInAmountChange?.(false);
  };


  const openAddColumn = (
    insertionIndex: number,
  ) => {
    setNewColumnAt(insertionIndex);
    setNewColumnName("");
    setNewColumnType("customText");
    setNewColumnIncluded(false);
  };

  const createCustomColumn = () => {
    const name = newColumnName.trim();
    if (!name || newColumnAt === null) return;

    const next = [...safeColumns];
    if (newColumnType === "unitCostQty") {
      const unitId = `cost_unit_${crypto.randomUUID()}`;
      const totalId = `cost_total_${crypto.randomUUID()}`;
      const unitColumn: QuotationColumn = {
        id: unitId,
        label: `${name} Unit Cost`,
        kind: "customCurrency",
        visible: true,
        calculationType: "unitCostQty",
        calculationRole: "unitCost",
        linkedColumnId: totalId,
        includeInAmount: false,
      };
      const totalColumn: QuotationColumn = {
        id: totalId,
        label: `${name} Total Cost`,
        kind: "customCurrency",
        visible: true,
        calculationType: "unitCostQty",
        calculationRole: "totalCost",
        linkedColumnId: unitId,
        includeInAmount: newColumnIncluded,
      };
      next.splice(newColumnAt, 0, unitColumn, totalColumn);
      onIncludeRateInAmountChange?.(false);
    } else {
      next.splice(newColumnAt, 0, {
        id: `custom_${crypto.randomUUID()}`,
        label: name,
        kind: newColumnType,
        visible: true,
        includeInAmount: newColumnType === "customNumber" && newColumnIncluded,
      });
    }
    onColumnsChange(next);
    setNewColumnAt(null);
  };


  const removeCustomColumn = (
    columnId: string,
  ) => {
    const selected = safeColumns.find(column => column.id === columnId);
    const linkedId = selected?.calculationType === "unitCostQty"
      ? selected.linkedColumnId
      : undefined;
    const removedIds = new Set([columnId, ...(linkedId ? [linkedId] : [])]);
    const hasValues = safeProducts.some(product =>
      [...removedIds].some(id => {
        const value = product.customValues?.[id];
        return value !== undefined && value !== null && value !== "";
      }),
    );
    if (
      selected?.calculationType === "unitCostQty" &&
      hasValues &&
      !window.confirm("This cost group contains entered values. Remove both linked columns and their values?")
    ) return;

    onColumnsChange(
      safeColumns.filter(
        (column) =>
          !removedIds.has(column.id),
      ),
    );

    onChange(
      safeProducts.map(
        (product) => {
          const nextValues = {
            ...product.customValues,
          };

          for (const id of removedIds) delete nextValues[id];

          return {
            ...product,
            customValues:
              nextValues,
          };
        },
      ),
    );
  };


  const openDescriptionEditor = (
    product: ProductLine,
  ) => {
    setDescriptionEditor({
      productId:
        product.id,
      value:
        product.description ||
        "",
    });
  };


  const closeDescriptionEditor =
    () => {
      setDescriptionEditor(
        null,
      );
    };


  const saveDescriptionEditor =
    () => {
      if (
        !descriptionEditor
      ) {
        return;
      }

      updateProduct(
        descriptionEditor.productId,
        {
          description:
            descriptionEditor.value,
        },
      );

      setDescriptionEditor(
        null,
      );
    };


  const renderEditorCell = (
    column: QuotationColumn,
    product: ProductLine,
    index: number,
  ) => {
    switch (column.kind) {
      case "serial":
        return (
          <span className="table-readonly-value">
            {index + 1}
          </span>
        );

      case "modelNumber":
      case "image":
        return (
          <input
            value={
              product.modelNumber ??
              String(
                product.customValues?.modelNumber ??
                  "",
              )
            }
            placeholder="Model / Part No."
            onChange={(event) =>
              updateProduct(
                product.id,
                {
                  modelNumber:
                    event.target.value,
                },
              )
            }
          />
        );

      case "description":
        return (
          <button
            type="button"
            title="Click to edit description"
            onClick={() =>
              openDescriptionEditor(
                product,
              )
            }
            style={{
              width:
                "100%",
              minWidth:
                "240px",
              maxWidth:
                "100%",
              minHeight:
                "38px",
              padding:
                "8px 10px",
              border:
                "1px solid #cbd5e1",
              background:
                "#ffffff",
              color:
                product.description
                  ? "#0f172a"
                  : "#94a3b8",
              textAlign:
                "left",
              font:
                "inherit",
              cursor:
                "text",
              overflow:
                "hidden",
              textOverflow:
                "ellipsis",
              whiteSpace:
                "nowrap",
            }}
          >
            {product.description ||
              "Click to enter description"}
          </button>
        );

      case "unit":
        return (
          <input
            value={product.unit}
            onChange={(event) =>
              updateProduct(
                product.id,
                {
                  unit:
                    event.target.value,
                },
              )
            }
          />
        );

      case "quantity":
        return (
          <input
            type="number"
            min="0"
            step="1"
            aria-label="Quantity"
            value={product.quantity}
            onChange={(event) =>
              updateProduct(
                product.id,
                {
                  quantity: Number(
                    event.target.value,
                  ),
                },
              )
            }
          />
        );

      case "unitPrice":
        return (
          <input
            type="number"
            min="0"
            step="0.01"
            value={product.unitPrice}
            onChange={(event) =>
              updateProduct(
                product.id,
                {
                  unitPrice: Number(
                    event.target.value,
                  ),
                },
              )
            }
          />
        );

      case "amount":
        return (
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "6px",
            }}
          >
            <input
              type="number"
              min="0"
              step="0.01"
              aria-label="Line amount"
              title={
                product.amount == null
                  ? "Automatic amount"
                  : "Manually entered amount"
              }
              value={
                product.amount ??
                lineBase(product, safeColumns, effectiveIncludeRateInAmount)
              }
              onChange={(event) => {
                const value = event.target.value;

                updateProduct(product.id, {
                  amount:
                    value === ""
                      ? null
                      : Math.max(0, Number(value)),
                });
              }}
            />

            {product.amount != null && (
              <button
                type="button"
                className="text-button"
                title="Restore automatic calculation"
                aria-label="Restore automatic amount"
                onClick={() =>
                  updateProduct(product.id, {
                    amount: null,
                  })
                }
              >
                Restore Auto
              </button>
            )}
            {product.amount != null ? (
              <span role="status" aria-label="Amount manually overridden">
                Manual override
              </span>
            ) : null}
          </div>
        );

      case "customNumber":
      case "customCurrency":
        if (
          column.calculationType === "unitCostQty" &&
          column.calculationRole === "totalCost"
        ) {
          return (
            <input
              type="number"
              min="0"
              step="0.01"
              readOnly
              aria-label={`${displayColumnLabel(column)} calculated total`}
              value={calculatedColumnValue(product, column, safeColumns).toFixed(2)}
            />
          );
        }
        if (
          column.calculationType === "unitCostQty" &&
          column.calculationRole === "unitCost"
        ) {
          const value = product.customValues?.[column.id];
          const numericValue = parseNumericValue(value);
          return (
            <input
              type="number"
              min="0"
              step="0.01"
              aria-label={displayColumnLabel(column)}
              value={
                value === "" || value === undefined || value === null
                  ? ""
                  : numericValue ?? ""
              }
              aria-invalid={
                String(value ?? "").trim() !== "" &&
                numericValue === undefined
              }
              title="Enter a unit cost."
              onChange={event => {
                const nextValue = event.target.value;
                updateCustomValue(
                  product.id,
                  column.id,
                  nextValue === "" ? "" : Number(nextValue),
                );
              }}
            />
          );
        }
        return (
          <input
            type="text"
            inputMode="decimal"
            value={String(product.customValues?.[column.id] ?? "")}
            aria-invalid={
              String(product.customValues?.[column.id] ?? "").trim() !== "" &&
              parseNumericValue(product.customValues?.[column.id]) === undefined
            }
            title="Enter a number; Indian grouping commas are accepted."
            onChange={event => {
              const value = event.target.value;
              const numeric = parseNumericValue(value);
              updateCustomValue(
                product.id,
                column.id,
                value === "" ? "" : numeric ?? value,
              );
            }}
          />
        );

      case "customText":
      default:
        return (
          <input
            value={String(
              product.customValues?.[
                column.id
              ] ?? "",
            )}
            onChange={(event) =>
              updateCustomValue(
                product.id,
                column.id,
                event.target.value,
              )
            }
          />
        );
    }
  };


  return (
    <div className="product-editor">
      <div className="column-manager">
        <div className="column-manager__heading">
          <div>
            <strong>
              Customize product columns
            </strong>

            <p>
              Model Number replaces the
              previous product-image column.
              Qty and Rate calculate totals automatically unless
              you manually override the Amount field.
            </p>
            <label style={{ display: "flex", alignItems: "center", gap: 8, marginTop: 8 }}>
              <input
                type="checkbox"
                checked={effectiveIncludeRateInAmount}
                onChange={event => onIncludeRateInAmountChange?.(event.target.checked)}
              />
              Include standard Rate × Qty in Amount
            </label>
          </div>
        </div>

        <div className="column-manager__list">
          {hasInvalidNumericValues ? (
            <p role="alert" style={{ color: "#b91c1c" }}>
              One or more numeric column values are invalid. Correct them before saving or generating the PDF.
            </p>
          ) : null}
          {legacyCostPairSuggestions.length > 0 ? (
            <div role="status" style={{ padding: 12, marginBottom: 12, border: "1px solid #cbd5e1", borderRadius: 6 }}>
              <strong>Possible quantity-based cost columns detected</strong>
              <p style={{ margin: "6px 0 10px" }}>
                Confirm a suggested pair to preserve its entered values and calculate its Total Cost from Qty. You can change either column’s type or link afterward.
              </p>
              {legacyCostPairSuggestions.map(({ unitColumn, totalColumn }) => (
                <div
                  key={`${unitColumn.id}:${totalColumn.id}`}
                  style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, marginTop: 8 }}
                >
                  <span>
                    {displayColumnLabel(unitColumn)} × Qty → {displayColumnLabel(totalColumn)}
                  </span>
                  <button
                    className="secondary-button"
                    type="button"
                    onClick={() => configureSuggestedPair(unitColumn.id, totalColumn.id)}
                  >
                    Confirm pair
                  </button>
                </div>
              ))}
            </div>
          ) : null}
          {safeColumns
            .filter(
              (column) =>
                column.kind !==
                "gstRate",
            )
            .map(
              (column) => (
                <div
                  className="column-config-row"
                  key={column.id}
                >
                  <label className="column-visible-toggle">
                    <input
                      type="checkbox"
                      checked={
                        column.visible
                      }
                      onChange={(
                        event,
                      ) =>
                        updateColumn(
                          column.id,
                          {
                            visible:
                              event
                                .target
                                .checked,
                          },
                        )
                      }
                    />

                    <span>Show</span>
                  </label>

                  <input
                    className="column-label-input"
                    value={
                      displayColumnLabel(
                        column,
                      )
                    }
                    onChange={(
                      event,
                    ) =>
                      updateColumn(
                        column.id,
                        {
                          label:
                            event.target
                              .value,
                        },
                      )
                    }
                  />

                  {isCustomColumn(
                    column,
                  ) ? (
                    <select
                      className="column-type-select"
                      aria-label={`Calculation type for ${displayColumnLabel(column)}`}
                      value={
                        column.calculationType === "unitCostQty"
                          ? column.calculationRole ?? "totalCost"
                          : column.kind
                      }
                      onChange={event => configureCustomColumn(
                        column.id,
                        event.target.value as ExistingColumnType,
                      )}
                    >
                      <option value="customText">Text</option>
                      <option value="customNumber">Number</option>
                      <option value="customCurrency">Currency</option>
                      <option value="unitCost">Unit Cost</option>
                      <option value="totalCost">Calculated Total Cost</option>
                    </select>
                  ) : (
                    <span className="column-system-badge">
                      System
                    </span>
                  )}

                  {column.calculationType === "unitCostQty" &&
                    column.calculationRole ? (
                    <label className="column-visible-toggle">
                      <span>
                        {column.calculationRole === "unitCost"
                          ? "Linked Total Cost"
                          : "Linked Unit Cost"}
                      </span>
                      <select
                        aria-label={`Linked cost column for ${displayColumnLabel(column)}`}
                        value={column.linkedColumnId ?? ""}
                        onChange={event => linkCostColumns(column.id, event.target.value)}
                      >
                        <option value="">Not linked</option>
                        {safeColumns
                          .filter(candidate =>
                            candidate.id !== column.id &&
                            candidate.calculationType === "unitCostQty" &&
                            candidate.calculationRole !== column.calculationRole,
                          )
                          .map(candidate => (
                            <option key={candidate.id} value={candidate.id}>
                              {displayColumnLabel(candidate)}
                            </option>
                          ))}
                      </select>
                    </label>
                  ) : null}

                  {column.kind !== "customText" &&
                    (column.calculationType !== "unitCostQty" ||
                      column.calculationRole === "totalCost") ? (
                    <label className="column-visible-toggle">
                      <input
                        type="checkbox"
                        checked={column.includeInAmount === true}
                        onChange={event => updateColumn(column.id, {
                          includeInAmount: event.target.checked,
                        })}
                      />
                      <span>Include in Amount</span>
                    </label>
                  ) : null}

                  {isCustomColumn(
                    column,
                  ) ? (
                    <button
                      className="text-button danger"
                      type="button"
                      onClick={() =>
                        removeCustomColumn(
                          column.id,
                        )
                      }
                    >
                      Remove
                    </button>
                  ) : (
                    <span className="column-remove-placeholder" />
                  )}
                </div>
              ),
            )}
        </div>
      </div>

      {newColumnAt !== null ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="add-column-title"
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 1000,
            background: "rgba(15, 23, 42, .45)",
            display: "grid",
            placeItems: "center",
          }}
        >
          <div style={{ background: "#fff", padding: 24, borderRadius: 8, width: "min(420px, 92vw)" }}>
            <h3 id="add-column-title">Add product column</h3>
            <label style={{ display: "grid", gap: 6, marginBottom: 12 }}>
              Column Name
              <input
                autoFocus
                value={newColumnName}
                onChange={event => setNewColumnName(event.target.value)}
                placeholder="e.g. Transportation"
              />
            </label>
            <label style={{ display: "grid", gap: 6, marginBottom: 12 }}>
              Column Type
              <select
                value={newColumnType}
                onChange={event => {
                  const type = event.target.value as NewColumnType;
                  setNewColumnType(type);
                  setNewColumnIncluded(type === "unitCostQty");
                }}
              >
                <option value="customText">Text</option>
                <option value="customNumber">Number</option>
                <option value="unitCostQty">Unit Cost × Qty — Automatic Calculation</option>
              </select>
            </label>
            {newColumnType !== "customText" ? (
              <label style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 16 }}>
                <input
                  type="checkbox"
                  checked={newColumnIncluded}
                  onChange={event => setNewColumnIncluded(event.target.checked)}
                />
                Include in Amount
              </label>
            ) : null}
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8 }}>
              <button type="button" className="secondary-button" onClick={() => setNewColumnAt(null)}>
                Cancel
              </button>
              <button
                type="button"
                className="add-product-button"
                disabled={!newColumnName.trim()}
                onClick={createCustomColumn}
              >
                Add Column
              </button>
            </div>
          </div>
        </div>
      ) : null}

      <div className="product-table-editor-wrap">
        <table className="product-table-editor">
          <thead>
            <tr>
              {visibleColumns.map(
                (
                  column,
                  index,
                ) => (
                  <>
                    <th
                      key={
                        column.id
                      }
                    >
                      {displayColumnLabel(
                        column,
                      )}
                    </th>

                    {index <
                    visibleColumns.length -
                      1 ? (
                      <th
                        key={`${column.id}-insert`}
                        className="add-column-between-cell"
                      >
                        <button
                          type="button"
                          className="add-column-between-button"
                          onClick={() =>
                            openAddColumn(
                              safeColumns.findIndex(
                                (
                                  item,
                                ) =>
                                  item.id ===
                                  column.id,
                              ) + 1,
                            )
                          }
                        >
                          + Add Column Here
                        </button>
                      </th>
                    ) : null}
                  </>
                ),
              )}

              <th className="product-action-column">
                Action
              </th>
            </tr>
          </thead>

          <tbody>
            {safeProducts.map(
              (
                product,
                index,
              ) => (
                <tr
                  key={product.id}
                >
                  {visibleColumns.map(
                    (
                      column,
                      columnIndex,
                    ) => (
                      <>
                        <td
                          key={
                            column.id
                          }
                        >
                          {renderEditorCell(
                            column,
                            product,
                            index,
                          )}
                        </td>

                        {columnIndex <
                        visibleColumns.length -
                          1 ? (
                          <td
                            key={`${column.id}-gap`}
                            className="add-column-between-body-cell"
                          />
                        ) : null}
                      </>
                    ),
                  )}

                  <td className="product-action-column">
                    <button
                      className="text-button danger"
                      type="button"
                      disabled={
                        safeProducts.length <=
                        1
                      }
                      onClick={() =>
                        removeProduct(
                          product.id,
                        )
                      }
                    >
                      Remove
                    </button>
                  </td>
                </tr>
              ),
            )}
          </tbody>
        </table>
      </div>

      <div className="product-editor__footer">
        <button
          className="add-product-button"
          type="button"
          onClick={() =>
            onChange([
              ...safeProducts,
              createProduct(gstEnabled),
            ])
          }
        >
          + Add Product
        </button>

        <button
          className="secondary-button"
          type="button"
          onClick={() =>
            openAddColumn(
              safeColumns.length,
            )
          }
        >
          + Add Column
        </button>

        {safeProducts.length > 0 ? (
          <div className="product-editor__summary">
            <span>
              Latest line total
            </span>

            <strong>
              {formatCurrency(
                (() => {
                  const latest =
                    safeProducts[
                      safeProducts.length - 1
                    ];

                  const base = lineBase(latest, safeColumns, effectiveIncludeRateInAmount);

                  const gstRate = gstEnabled
                    ? Math.max(
                        0,
                        Number(latest.gstRate) || 0,
                      )
                    : 0;

                  return base * (1 + gstRate / 100);
                })(),
              )}
            </strong>
          </div>
        ) : null}
      </div>

      {descriptionEditor ? (
        <div
          role="presentation"
          onMouseDown={(event) => {
            if (
              event.target ===
              event.currentTarget
            ) {
              closeDescriptionEditor();
            }
          }}
          style={{
            position:
              "fixed",
            inset: 0,
            zIndex:
              10000,
            display:
              "flex",
            alignItems:
              "center",
            justifyContent:
              "center",
            padding:
              "24px",
            background:
              "rgba(15, 23, 42, 0.48)",
          }}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="description-editor-title"
            style={{
              width:
                "min(820px, 100%)",
              maxHeight:
                "calc(100vh - 48px)",
              overflowY:
                "auto",
              border:
                "1px solid #cbd5e1",
              background:
                "#ffffff",
              boxShadow:
                "0 24px 70px rgba(15, 23, 42, 0.24)",
              padding:
                "24px",
            }}
          >
            <div
              style={{
                display:
                  "flex",
                justifyContent:
                  "space-between",
                gap:
                  "20px",
                alignItems:
                  "flex-start",
                marginBottom:
                  "16px",
              }}
            >
              <div>
                <h3
                  id="description-editor-title"
                  style={{
                    margin: 0,
                    color:
                      "#0f172a",
                    fontSize:
                      "20px",
                  }}
                >
                  Edit Description
                </h3>

                <p
                  style={{
                    margin:
                      "6px 0 0",
                    color:
                      "#64748b",
                    fontSize:
                      "13px",
                    lineHeight:
                      1.5,
                  }}
                >
                  Type or paste the full
                  product / service description.
                </p>
              </div>

              <button
                type="button"
                aria-label="Close description editor"
                onClick={
                  closeDescriptionEditor
                }
                style={{
                  width:
                    "34px",
                  height:
                    "34px",
                  border:
                    "1px solid #cbd5e1",
                  background:
                    "#ffffff",
                  color:
                    "#475569",
                  fontSize:
                    "20px",
                  cursor:
                    "pointer",
                }}
              >
                ×
              </button>
            </div>

            <textarea
              autoFocus
              value={
                descriptionEditor.value
              }
              placeholder="Enter the complete description here..."
              onChange={(event) =>
                setDescriptionEditor(
                  (
                    previous,
                  ) =>
                    previous
                      ? {
                          ...previous,
                          value:
                            event.target
                              .value,
                        }
                      : previous,
                )
              }
              onKeyDown={(event) => {
                if (
                  event.key ===
                  "Escape"
                ) {
                  closeDescriptionEditor();
                }

                if (
                  event.key ===
                    "Enter" &&
                  (event.ctrlKey ||
                    event.metaKey)
                ) {
                  event.preventDefault();
                  saveDescriptionEditor();
                }
              }}
              style={{
                boxSizing:
                  "border-box",
                width:
                  "100%",
                minHeight:
                  "280px",
                padding:
                  "14px",
                border:
                  "1px solid #94a3b8",
                outline:
                  "none",
                resize:
                  "vertical",
                background:
                  "#ffffff",
                color:
                  "#0f172a",
                font:
                  "inherit",
                fontSize:
                  "14px",
                lineHeight:
                  1.65,
                whiteSpace:
                  "pre-wrap",
              }}
            />

            <div
              style={{
                display:
                  "flex",
                alignItems:
                  "center",
                justifyContent:
                  "space-between",
                gap:
                  "12px",
                marginTop:
                  "14px",
                flexWrap:
                  "wrap",
              }}
            >
              <span
                style={{
                  color:
                    "#64748b",
                  fontSize:
                    "12px",
                }}
              >
                {
                  descriptionEditor
                    .value
                    .length
                }{" "}
                characters · Ctrl/Cmd + Enter to save
              </span>

              <div
                style={{
                  display:
                    "flex",
                  gap:
                    "10px",
                }}
              >
                <button
                  type="button"
                  className="secondary-button"
                  onClick={
                    closeDescriptionEditor
                  }
                >
                  Cancel
                </button>

                <button
                  type="button"
                  className="primary-button"
                  onClick={
                    saveDescriptionEditor
                  }
                >
                  Save Description
                </button>
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
