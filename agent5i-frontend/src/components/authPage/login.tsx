import { getLogin } from "@/app/services/auth/login";
import { useToast } from "@/hooks/use-toast";
import { useRouter, useSearchParams } from "next/navigation";
import React, { useState, useEffect } from "react";
import UserIcon from "../icons/userIcon";
import PassIcon from "../icons/passwordIcon";
import { getPermissions } from "@/app/services/auth/permissions";
import { Button } from "../ui/button";
import { cn } from "@/lib/utils";
import { getLLMDetails } from "@/app/services/profile";
import { cookieUtils } from "@/lib/cookieUtils";
import Cookies from "js-cookie";

type Props = {
  setForgotPassword: (forgotPassword: boolean) => void;
};

const Login = ({ setForgotPassword }: Props) => {
  const { toast } = useToast();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const router = useRouter();
  // const menu = ["agent", "customagent", "recipe", "tools", "solutions"];
  const [loginLoading, setLoginLoading] = useState(false);
  const searchParams = useSearchParams();
  const nextUrl = searchParams?.get("next");

  // function findKeyWithViewPermission(arr: any, permissions: any) {
  //   for (const key of arr) {
  //     if (permissions[key] && permissions[key].includes(`view_${key}`)) {
  //       return key;
  //     }
  //   }
  //   return null;
  // }

  const isTokenValid = (token: string) => {
    if (!token) return false;
    try {
      const payload = JSON.parse(atob(token.split(".")[1]));
      return payload.exp * 1000 > Date.now();
    } catch (error) {
      return false;
    }
  };

  useEffect(() => {
    const token = cookieUtils.get("access-token");
    if (token && isTokenValid(token)) {
      router.push("/home");
    }
  }, [router]);

  const handleForgotPassword = (e: React.MouseEvent) => {
    e.preventDefault();
    setForgotPassword(true);
  };

  const handleLogin = async (e: React.MouseEvent) => {
    e.preventDefault();

    if (!email || !password) {
      toast({
        title: "Error!",
        description: "All fields are mandatory",
        variant: "destructive"
      });
      return;
    }

    setLoginLoading(true);

    const formData = new FormData();
    formData.append("username", email.toLowerCase());
    formData.append("password", password);

    try {
      const response = await getLogin(formData);

      if (!response?.access) {
        toast({
          title: "Error!",
          description: response?.detail,
          variant: "destructive"
        });
        setLoginLoading(false);
        return;
      }

      // Set tokens in cookies
      cookieUtils.set("access-token", response.access);
      Cookies.set("access-token", response.access, );
      // cookieUtils.set("loginStatus", "true");
      // cookieUtils.set("refresh-token", response.refresh);

      try {
        // Get permissions
        const permission = await getPermissions();
        console.log("Permissions: ", permission);
        
        if (!permission?.permissions) {
          toast({
            title: "Error!",
            description: "Failed to fetch permissions",
            variant: "destructive"
          });
          setLoginLoading(false);
          return;
        }
        cookieUtils.setJSON("permissions", permission?.permissions);
        
        try {
          // Handle navigation and LLM details in parallel
          await Promise.all([
            // Navigate to home page or nextUrl if specified
            Promise.resolve().then(() => {
              nextUrl ? router.push(nextUrl) : router.push("/home");
            }),
            // Get LLM details
            (async () => {
              try {
                const data = await getLLMDetails();
                if (data?.status === "success") {
                  cookieUtils.setJSON("llmConnections", data?.data);
                } else {
                  toast({
                    title: "Warning",
                    description: "Failed to fetch LLM connections",
                    variant: "destructive"
                  });
                  console.error("Error fetching LLM connections: ", data?.message);
                }
              } catch (error) {
                console.error("Failed to fetch LLM details:", error);
                toast({
                  title: "Error!",
                  description: "Failed to fetch LLM details",
                  variant: "destructive"
                });
                
              }
            })()
          ]);
        } finally {
          setLoginLoading(false);
        }
      } catch (error) {
        console.error("Failed to fetch permissions:", error);
        toast({
          title: "Error!",
          description: "Failed to fetch user permissions",
          variant: "destructive"
        });
        setLoginLoading(false);
      }
    } catch (error) {
      console.error("Login error:", error);
      toast({
        title: "Error!",
        description: "Failed to login. Please try again.",
        variant: "destructive"
      });
      setLoginLoading(false);
    }
  };

  return (
    <form className="flex flex-col gap-6 justify-center" method="POST">
      <div className="w-full relative">
        <div className="p-2 absolute left top-1/2 transform -translate-y-1/2">
          <UserIcon className="w-6 h-4 border-r-2" />
        </div>
        <input
          type="text"
          className="border-b-primary pl-10  rounded-sm focus-visible:outline-none focus-visible:border-b-2 w-full p-2 text-sm"
          name="email"
          id="email"
          placeholder="Email Id"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
      </div>
      <div className="gap-1 flex flex-col">
        <div className="w-full relative">
          <div className="p-2 absolute left top-1/2 transform -translate-y-1/2">
            <PassIcon className="w-6 h-4 border-r-2" />
          </div>
          <input
            type="password"
            className="border-b-primary pl-10  rounded-sm focus-visible:outline-none focus-visible:border-b-2 w-full p-2 text-sm"
            name="password"
            id="password"
            placeholder="Password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </div>
        <div className="text-right text-sm">
          <span onClick={handleForgotPassword} className="text-primary cursor-pointer">
            Forgot Password?
          </span>
        </div>
      </div>
      <div className="self-center w-full">
        <Button onClick={handleLogin} className="w-full p-2 rounded-xl   text-lg font-semibold">
          {loginLoading && (
            <svg
              xmlns="http://www.w3.org/2000/svg"
              width="24"
              height="24"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              className={cn("animate-spin mr-2")}
            >
              <path d="M21 12a9 9 0 1 1-6.219-8.56" />
            </svg>
          )}
          {loginLoading ? "Wait a moment..." : "LOGIN"}
        </Button>
      </div>
    </form>
  );
};

export default Login;
