import { Icon } from "./Icon";

type ChipProps = {
  label: string;
  selected?: boolean;
  onClick?: () => void;
  icon?: string;
  iconClassName?: string;
};

export function Chip({
  label,
  selected,
  onClick,
  icon,
  iconClassName,
}: ChipProps) {
  const base =
    "inline-flex items-center gap-gutter-xs rounded-full border px-gutter-md py-2 font-body text-label-lg transition-colors duration-state-change";
  const selectedCls =
    "border-light-primary bg-light-primary text-light-on-primary";
  const idleCls =
    "border-light-outline-variant bg-light-surface-container-lowest text-light-on-surface hover:border-light-primary";

  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onClick}
      className={`${base} ${selected ? selectedCls : idleCls}`}
    >
      {selected ? (
        <Icon name="check" className="text-[16px]" />
      ) : icon ? (
        <Icon name={icon} className={iconClassName || "text-[18px]"} />
      ) : null}
      <span>{label}</span>
    </button>
  );
}
