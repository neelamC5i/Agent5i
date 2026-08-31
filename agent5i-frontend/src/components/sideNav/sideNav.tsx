import Logout from "../icons/logout";
import Agents from "../icons/agents";
import SideNavLink from "./sideNavLink";
import Recipe from "../icons/recipeicon";
import ToolIcon from "../icons/toolsicon";
import HomeIcon from "../icons/home";
import { useRouter } from "next/navigation";
import AgentBuilder from "../icons/agentBuilderIcon";
import { GearIcon, RocketIcon } from "@radix-ui/react-icons";
import { LightbulbIcon, CalendarRange, Vault, FolderOpen, BookOpen, ScrollText } from "lucide-react";
import { cookieUtils } from "@/lib/cookieUtils";
const SideNav = ({ isCollapsed, setIsCollapsed }: any) => {
  const router = useRouter();

  const menuList = cookieUtils.getJSON("permissions") || {};

  const handleLogout = () => {
    sessionStorage.clear(); // We should keep this to clear sessionStorage items
    localStorage.clear(); // We should keep this to clear localStorage items
    cookieUtils.remove("access-token");
    // cookieUtils.remove("refresh-token");
    cookieUtils.remove("permissions");
    // cookieUtils.remove("loginStatus");
    cookieUtils.remove("llmConnections");

    router.push("/");
  };

  const links = [
    {
      icon: HomeIcon,
      path: ["/home"],
      title: "Home",
      permission_name: "agent"
    },
    {
      icon: CalendarRange,
      path: ["/planner/dashboard"],
      title: "Planner",
      permission_name: "planner"
    },
    {
      icon: Agents,
      path: ["/agent", "/agent/[id]"],
      title: "Library",
      permission_name: "agent"
    },
    {
      icon: LightbulbIcon,
      path: ["/solutions", "/solutions/[id]"],
      title: "Solutions",
      permission_name: "solutions"
    },
    {
      icon: AgentBuilder,
      path: ["/agentbuilder"],
      title: "SDK",
      permission_name: "customagent"
    },
    {
      icon: Recipe,
      path: isCollapsed
        ? [
            "/recipe/inactive",
            "/recipe/active",
            "/recipe/inactive/flow",
            "/recipe/inactive/[id]",
            "/recipe/active/flowhistory/[id]",
            "/recipe/inactive/edit/[id]",
            "/recipe/inactive/flowhistory/[id]"
          ]
        : [""],
      title: "Orchestrator",
      permission_name: "recipe",
      subLinks: [
        {
          icon: GearIcon,
          path: [
            "/recipe/inactive",
            "/recipe/inactive/flow",
            "/recipe/inactive/[id]",
            "/recipe/inactive/edit/[id]",
            "/recipe/inactive/flowhistory/[id]"
          ],
          title: "Inactive"
        },
        {
          icon: RocketIcon,
          path: ["/recipe/active", "/recipe/active/flowhistory/[id]"],
          title: "Active"
        }
      ]
    },
    {
      icon: ToolIcon,
      path: ["/tools"],
      title: "Tools/MCP",
      permission_name: "tool"
    },
    {
      icon: BookOpen,
      path: ["/knowledgebase"],
      title: "Knowledge Base",
      permission_name: "agent"
    },
    {
      icon: Vault,
      path: ["/vault"],
      title: "Vault",
      permission_name: "agent"
    },
    {
      icon: FolderOpen,
      path: ["/workspace"],
      title: "Workspace",
      permission_name: "agent"
    },
    {
      icon: ScrollText,
      path: ["/documentation"],
      title: "Documentation",
      permission_name: "agent"
    },
    {
      icon: Logout,
      path: ["/"],
      title: "Logout",
      action: handleLogout
    }
  ].filter((link) => {
    if (link.title === "Logout" || link.title === "Home") {
      return true;
    }

    return link.permission_name && menuList[link.permission_name]?.includes("view_" + link.permission_name);
  });

  return (
    <nav
      className={`bg-gray-800 shadow-sm shadow-foreground fixed top-14 h-[calc(100%-56px)] left-0 z-50 transition-all duration-300 ${
        isCollapsed ? "w-16" : "w-52"
      } rounded-r-sm`}
      onMouseEnter={() => setIsCollapsed(false)}
      onMouseLeave={() => setIsCollapsed(true)}
    >
      <ul className="mt-3 w-full">
        {links.map((x, index) => (
          <li key={`link${index}`}>
            <SideNavLink
              Icon={<x.icon className="w-5 h-5 font-thin" />}
              path={x.path}
              title={x.title}
              key={`iconLink${index}`}
              isCollapsed={isCollapsed}
              onClick={x.action}
              hasSubLinks={!!x.subLinks}
            />
            {x.subLinks && !isCollapsed && (
              <ul className="ml-6">
                {x.subLinks.map((subLink, subIndex) => (
                  <SideNavLink
                    key={`subLink${subIndex}`}
                    path={subLink.path}
                    title={subLink.title}
                    Icon={<subLink.icon className="w-4 h-4 font-thin" />}
                    isCollapsed={isCollapsed}
                  />
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </nav>
  );
};

export default SideNav;
