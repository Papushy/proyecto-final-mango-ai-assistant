import { useEffect, useRef, useState } from "react";

export type AppTab = "conversation" | "routines" | "usage";

const tabs: { id: AppTab; label: string }[] = [
  { id: "conversation", label: "Conversación" },
  { id: "routines", label: "Rutinas" },
  { id: "usage", label: "Consumo de tokens" },
];

type NavMenuProps = {
  active: AppTab;
  onChange: (tab: AppTab) => void;
};

/** Desplegable de navegación, arriba a la derecha. */
export function NavMenu({ active, onChange }: NavMenuProps) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLElement>(null);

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
    <nav
      ref={root}
      className="nav-menu"
      aria-label="Navegación principal"
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          setOpen(false);
        }
      }}
    >
      <button
        type="button"
        className="nav-menu__toggle"
        aria-label="Menú"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        ☰
      </button>
      {open ? (
        <div className="nav-menu__items">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              className={`nav-menu__item${active === tab.id ? " nav-menu__item--active" : ""}`}
              aria-current={active === tab.id ? "page" : undefined}
              onClick={() => {
                setOpen(false);
                onChange(tab.id);
                window.scrollTo(0, 0);
              }}
            >
              {tab.label}
            </button>
          ))}
        </div>
      ) : null}
    </nav>
  );
}
