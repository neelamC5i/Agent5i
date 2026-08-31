"use client";
// import Footer from "@/components/footer/footer";
import Header from "@/components/header/header";
import SideNav from "@/components/sideNav/sideNav";
import IdleDetectionComponent from "@/lib/IdleDetection";
import UniversalChatbot from "@/components/UniversalChatbot";
import { WorkflowContextProvider } from "@/context/WorkflowContext";
import { useRouter, usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { cookieUtils } from "@/lib/cookieUtils";
// import { getPermissions } from "@/app/services/auth/permissions";
// import { getLLMDetails } from "@/app/services/profile";
// import { accessToken } from "../services/config";

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const router = useRouter();
  const pathname = usePathname();
  const [layoutStatus, setLayoutStatus] = useState(false);
  const [isCollapsed, setIsCollapsed] = useState(true);

  // useEffect(() => {
  //   const checkTokenAndFetchUserData = async () => {
  //     const token = cookieUtils.get("access-token");

  //     if (!token) {
  //       router.push('/');
  //       return;
  //     }

  //     try {
  //       const payload = JSON.parse(atob(token.split(".")[1]));
  //       if (payload.exp * 1000 > Date.now()) {
  //         setLayoutStatus(true);

  //         // Check if permissions and LLM connections exist in sessionStorage
  //         await fetchUserDataIfNeeded();
  //       } else {
  //         router.push('/');
  //       }
  //     } catch (error) {
  //       console.error("Invalid token:", error);
  //       router.push('/');
  //     }
  //   };

  //   checkTokenAndFetchUserData();
  // }, []);

  // Helper function to fetch and store user data if not already in sessionStorage
  // const fetchUserDataIfNeeded = async () => {
  //   // Check if permissions already exist in sessionStorage
  //   const storedPermissions = sessionStorage.getItem("permissions");
  //   const storedLLMConnections = sessionStorage.getItem("llmConnections");

  //   // Fetch permissions if needed
  //   if (!storedPermissions) {
  //     try {
  //       const permission = await getPermissions();
  //       if (permission?.permissions) {
  //         sessionStorage.setItem("permissions", JSON.stringify(permission.permissions));
  //       } else {
  //         console.error("Failed to fetch permissions");
  //       }
  //     } catch (error) {
  //       console.error("Error fetching permissions:", error);
  //     }
  //   }

  //   // Fetch LLM connections if needed
  //   if (!storedLLMConnections) {
  //     try {
  //       const data = await getLLMDetails();
  //       if (data?.status === "success") {
  //         sessionStorage.setItem("llmConnections", JSON.stringify(data?.data));
  //       } else {
  //         console.error("Failed to fetch LLM connections");
  //       }
  //     } catch (error) {
  //       console.error("Error fetching LLM connections:", error);
  //     }
  //   }
  // };

  useEffect(() => {
    const token = cookieUtils.get("access-token");

    if (!token) {
      router.push("/");
      return;
    }

    try {
      const payload = JSON.parse(atob(token.split(".")[1]));
      if (payload.exp * 1000 > Date.now()) {
        setLayoutStatus(true);
      } else {
        router.push("/");
      }
    } catch (error) {
      console.error("Invalid token:", error);
      router.push("/");
    }
  }, []);

  useEffect(() => {
    // Get permissions from sessionStorage
    const permissionsString = sessionStorage.getItem("permissions");
    if (!permissionsString) return; // If permissions aren't loaded yet, don't do permission check

    const permissionList = JSON.parse(permissionsString);

    let requiredPathname = pathname?.split("/")[1];
    if (requiredPathname === "tools") {
      requiredPathname = "tool";
    }
    if (requiredPathname === "agentbuilder") {
      requiredPathname = "customagent";
    }

    // Skip permission check for solutions path or empty pathname
    if (
      requiredPathname &&
      requiredPathname !== "solutions" &&
      requiredPathname !== "agentRequest" &&
      requiredPathname !== "recipeRequest" &&
      requiredPathname !== "pattern" &&
      requiredPathname !== "home" &&
      requiredPathname !== "traces" &&
      requiredPathname !== "vault" &&
      requiredPathname !== "knowledgebase" &&
      requiredPathname !== "workspace" &&
      requiredPathname !== "documentation" &&
      requiredPathname !== "planner" &&
      (!permissionList[requiredPathname] || !permissionList[requiredPathname]?.includes(`view_${requiredPathname}`))
    ) {
      router.push("/");
    }
  }, [pathname]);

  return (
    <WorkflowContextProvider>
      <div>
        <IdleDetectionComponent />
        {layoutStatus && (
          <div>
            <Header />
            <SideNav isCollapsed={isCollapsed} setIsCollapsed={setIsCollapsed} />
            <div className={`transition-all duration-300 pb-2 ${isCollapsed ? "ml-[66px]" : "ml-56"}`}>
              {children}
            </div>
              {/* <Footer /> */}
            <UniversalChatbot />
          </div>
        )}
      </div>
    </WorkflowContextProvider>
  );
}
