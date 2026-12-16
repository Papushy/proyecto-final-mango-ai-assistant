import { useEffect, useRef, useState } from "react";

type RowMenuProps = {
  label: string;
  items: { label: string; onSelect: () => void; danger?: boolean }[];
  disabled?: boolean;
};

/** Acciones de una fila tras un botón de tres puntos. */
export function RowMenu({ label, items, disabled = false }: RowMenuProps) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) {
      return;
    }
    const close = (event: PointerEvent) => {
      if (!root.current?.contains(event.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener("pointerdown", close);
    return () => document.removeEventListener("pointerdown", close);
  }, [open]);

  return (
    <div
      ref={root}
      className="row-menu"
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          setOpen(false);
        }
      }}
    >
      <button
        type="button"
        className="row-menu__toggle"
        aria-label={label}
        aria-expanded={open}
        disabled={disabled}
        onClick={() => setOpen((value) => !value)}
      >
        ⋮
      </button>
      {open && !disabled ? (
        <div className="row-menu__items">
          {items.map((item) => (
            <button
              key={item.label}
              type="button"
              className={`row-menu__item${item.danger ? " row-menu__item--danger" : ""}`}
              onClick={() => {
                setOpen(false);
                item.onSelect();
              }}
            >
              {item.label}
            </button>
          ))}
        </div>
      ) : null}
    </div>
  );
}
