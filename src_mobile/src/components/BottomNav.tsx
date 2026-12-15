export type AppTab = "conversation" | "routines";

type BottomNavProps = {
  active: AppTab;
  onChange: (tab: AppTab) => void;
};

const tabs: { id: AppTab; label: string }[] = [
  { id: "conversation", label: "Conversación" },
  { id: "routines", label: "Rutinas" },
];

export function BottomNav({ active, onChange }: BottomNavProps) {
  return (
    <nav className="bottom-nav" aria-label="Navegación principal">
      {tabs.map((tab) => (
        <button
          key={tab.id}
          type="button"
          className={`bottom-nav__item${active === tab.id ? " bottom-nav__item--active" : ""}`}
          aria-current={active === tab.id ? "page" : undefined}
          onClick={() => onChange(tab.id)}
        >
          {tab.label}
        </button>
      ))}
    </nav>
  );
}