"use client";
import Image from "next/image";
import Course5iIcon from "@/public/cousre5i.svg";
// import { Avatar } from "../ui/avatar";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuGroup,
  DropdownMenuItem
} from "../ui/dropdown-menu";
import { useRouter } from "next/navigation";
import Notification from "./component/notification";
import { AvatarIcon, TokensIcon } from "@radix-ui/react-icons";
import { Popover, PopoverContent, PopoverTrigger } from "../ui/popover";
// import { Button } from "../ui/button";
import Customizer from "./component/Customizer";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "../ui/tooltip";
import { useEffect, useState } from "react";
import { getUserData } from "@/app/services/profile";
import { user } from "../../../types/profile";
const Header = () => {
  const router = useRouter();
  const [themePopover, setThemePopover] = useState(false);
  const [userinfo, setUserInfo] = useState<user | null>(null);

  const handleProfileClick = () => {
    router.push(`/useraccess`);
  };

  const handleTraceClick = () => {
    router.push(`/traces`);
  };
  
  useEffect(() => {
    getUserData()
      .then((response) => {
        if (response) setUserInfo(response.data);
        else console.error("Unexpected response format: ", response);
      })
      .catch((error) => console.error("Error fetching token data: ", error));
  }, []);

  // This effect can be used to perform any side effects when the component mounts or updates
  return (
    <header className="flex h-14 items-center sticky top-0 z-[100] w-full border-b-4 border-b-primary backdrop-blur-sm px-8 bg-secondary">
      <Image
        className="relative dark:drop-shadow-[0_0_0.3rem_#ffffff70] dark:invert cursor-pointer"
        src={Course5iIcon}
        alt="C5i Logo"
        priority
        onClick={() => router.push("/home")}
      />

      <TooltipProvider>
        <div className="flex flex-1 items-center justify-end  gap-3">
          {/* <ThemeToggler /> */}
          <Tooltip>
            <Popover open={themePopover} onOpenChange={setThemePopover} >
              <TooltipTrigger>
                <PopoverTrigger asChild>
                  <TokensIcon width="28" height="28" />
                </PopoverTrigger>
              </TooltipTrigger>
              <PopoverContent align="start" className="z-[100] w-[340px] rounded-[12px] bg-popover">
                <Customizer setThemePopover={setThemePopover} />
              </PopoverContent>
            </Popover>
            <TooltipContent className="p-2  bg-gray-400 rounded-xl" arrowPadding={3}>
              <p className="text-xs">Change Theme</p>
            </TooltipContent>
          </Tooltip>

          <Tooltip>
            <TooltipTrigger>
              <Notification />
            </TooltipTrigger>
            <TooltipContent className="p-2  bg-gray-400  rounded-xl" arrowPadding={3}>
              <p className="text-xs">Notifications</p>
            </TooltipContent>
          </Tooltip>

          <DropdownMenu>
            <Tooltip>
              <TooltipTrigger>
                <DropdownMenuTrigger asChild>
                  <AvatarIcon width="28" height="28" />
                </DropdownMenuTrigger>
              </TooltipTrigger>
              <TooltipContent className="p-2  bg-gray-400 rounded-xl" arrowPadding={3}>
                <p className="text-xs">Account</p>
              </TooltipContent>
            </Tooltip>
            <DropdownMenuContent className="z-[100] w-56">
              <DropdownMenuLabel>My Account</DropdownMenuLabel>
              <DropdownMenuSeparator />
              <DropdownMenuGroup>
                <DropdownMenuItem className="p-2" onClick={handleProfileClick}>
                  <span>Profile</span>
                </DropdownMenuItem>
                {userinfo && userinfo?.is_staff && (
                  <DropdownMenuItem className="p-2" onClick={() => router.push("/agentRequest")}>
                    <span>Agent Requests</span>
                  </DropdownMenuItem>
                )}
                <DropdownMenuItem className="p-2" onClick={handleTraceClick}>
                  <span>Traces</span>
                </DropdownMenuItem>
              </DropdownMenuGroup>
            </DropdownMenuContent>
          </DropdownMenu>
        </div>
      </TooltipProvider>
    </header>
  );
};
export default Header;
