import Link from "next/link";
import { usePathname } from "next/navigation";

export interface SideNavLinkProps {
  path: string[];
  title: string;
  Icon: React.ReactElement;
  onClick?: () => void;
  isCollapsed: boolean;
  hasSubLinks?: boolean;
}

const SideNavLink = ({ path, title, Icon, isCollapsed, onClick, hasSubLinks }: SideNavLinkProps) => {
  const pathname = usePathname();
  const handleClick = (e: React.MouseEvent<HTMLAnchorElement, MouseEvent>) => {
    if (onClick) {
      e.preventDefault();
      onClick();
    }
  };
  const isActive = (paths: any) => {
    return paths.some((path: any) => {
      const regexPath = path.replace(/\[.*?\]/g, "[^/]+");
      const regex = new RegExp(`^${regexPath}$`);
      return pathname ? regex.test(pathname) : false;
    });
  };
  return (
    <li
      className={`flex flex-row h-11 items-center text-white [&.active]:border-l-[4px] [&.active]:accent [&.active]:bg-primary [&.active]:text-primary-foreground ${
        isActive(path) ? "active" : ""
      }`}
    >
      {hasSubLinks ? (
        <span className="flex ml-2.5 flex-row gap-2 items-center cursor-default">
          {Icon}
          {!isCollapsed && <span className="text-xs font-normal leading-none">{title}</span>}
        </span>
      ) : (
        <Link href={path[0]} className={`flex ml-2.5 flex-row gap-2 items-center w-full`} onClick={handleClick}>
          {Icon}
          {!isCollapsed && <span className="text-xs font-normal leading-none">{title}</span>}
        </Link>
      )}
    </li>
  );
};

export default SideNavLink;
