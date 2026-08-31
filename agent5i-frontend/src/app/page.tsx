"use client";

import React, { useState } from "react";
import { Toaster } from "@/components/ui/toaster";
import ForgotPassword from "@/components/authPage/forgotPassword";
import Login from "@/components/authPage/login";
import SignUp from "@/components/authPage/signUp";
import { WavyBackground } from "@/components/ui/wavy-background";
import { TypewriterEffectSmooth } from "@/components/ui/typewriter-effect";
import { SparklesCore } from "@/components/ui/sparkles";
import { Modal, ModalBody, ModalContent, ModalTrigger } from "@/components/ui/animated-modal";
import Course5iIcon from "@/public/cousre5i.svg";
import Crawleragent from "@/public/CrawlerAgent.png";
import DataanalyzerAgent from "@/public/DataAnalyzerAgent.png";
import DocumentSummarizerAgent from "@/public/DocumentSummarizerAgent.png";
import MetadataCrawlerAgent from "@/public/MetadataCrawlerAgent.png";
import ResearcherAgent from "@/public/ResearcherAgent.png";
import TranslatorAgent from "@/public/TranslatorAgent.png";
import Image from "next/image";
import { FeaturesSectionDemo } from "@/components/authPage/component/feature";
// import { getPermissions } from "@/app/services/auth/permissions";
// import { getLLMDetails } from "@/app/services/profile";
// import { cn } from "@/lib/utils";

export default function Home() {
  const [forgotPassword, setForgotPassword] = useState(false);
  // const [isAutoLoggingIn, setIsAutoLoggingIn] = useState(false);

  // useEffect(() => {
  //   const autoLogin = async () => {
  //     const token = cookieUtils.get("access-token");
      
  //     if (!token) return;
      
  //     try {
  //       const payload = JSON.parse(atob(token.split(".")[1]));
  //       if (payload.exp * 1000 > Date.now()) {
  //         // Set loading state to true to show loading indicator
  //         setIsAutoLoggingIn(true);
          
  //         // If token is valid, ensure permissions and LLM connections are in sessionStorage
  //         await fetchUserDataIfNeeded();
          
  //         // Add a small delay to make the loading state visible (optional)
  //         await new Promise(resolve => setTimeout(resolve, 300));
          
  //         // Redirect to agent page
  //         router.replace("/agent");
  //       }
  //     } catch (error) {
  //       console.error("Invalid token:", error);
  //       setIsAutoLoggingIn(false);
  //     }
  //   };

  //   autoLogin();
  // }, []);

  // // Helper function to fetch and store user data if not already in sessionStorage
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
  //       }
  //     } catch (error) {
  //       console.error("Error fetching LLM connections:", error);
  //     }
  //   }
  // };

  // useEffect(() => {
  //   const token = cookieUtils.get("access-token");
  //   if (!token) {
  //     return;
  //   }

  //   try {
  //     const payload = JSON.parse(atob(token.split(".")[1]));
  //     if (payload.exp * 1000 > Date.now()) {
  //       router.replace("/home");
  //     }
  //   } catch (error) {
  //     console.error("Invalid token:", error);
  //   }
  // }, []);

  return (
    <div className="relative min-h-screen overflow-x-hidden">
      <div className="absolute inset-0">
        <WavyBackground className="pb-40">
          <div className="w-full h-20 relative">
            {/* Gradients */}
            <div className="absolute inset-x-20 top-0 bg-gradient-to-r from-transparent via-indigo-500 to-transparent h-[2px] w-4/5 blur-sm" />
            <div className="absolute inset-x-20 top-0 bg-gradient-to-r from-transparent via-indigo-500 to-transparent h-px w-3/4" />
            <div className="absolute inset-x-60 top-0 bg-gradient-to-r from-transparent via-sky-500 to-transparent h-[5px] w-1/4 blur-sm" />
            <div className="absolute inset-x-60 top-0 bg-gradient-to-r from-transparent via-sky-500 to-transparent h-px w-1/4" />

            {/* Core component */}
            <SparklesCore
              background="transparent"
              minSize={0.4}
              maxSize={1}
              particleDensity={1000}
              className="w-full h-full"
              particleColor="#FFFFFF"
            />
          </div>
          <p className="text-2xl md:text-4xl lg:text-8xl text-white font-bold inter-var text-center">Agent5i</p>

          <div className="text-center">
            <TypewriterEffectSmooth
              words={[
                {
                  text: "Where",
                  className: "text-white text-center text-2xl font-bold inter-var"
                },
                {
                  text: "you",
                  className: "text-white text-center text-2xl font-bold inter-var"
                },
                {
                  text: "Automate",
                  className: "text-white text-center text-4xl font-bold inter-var"
                },
                {
                  text: "the",
                  className: "text-white text-center text-2xl font-bold inter-var"
                },
                {
                  text: "Unautomatable",
                  className: "text-white text-center text-4xl font-bold inter-var"
                }
              ]}
            />
          </div>
        </WavyBackground>
      </div>

      {/* Logo at top-left corner */}
      <div className="absolute top-0 left-0 p-4">
        <Image src={Course5iIcon} alt="C5i Logo" priority className="bg-white px-2 py-1 rounded-lg" />
      </div>

      <div className="relative z-10 flex items-center min-h-screen">
        <Toaster />
        <div className="flex w-full items-center justify-center mt-48">
          {/* {isAutoLoggingIn ? (
            // Show loading message when auto-logging in
            <div className="flex flex-col items-center bg-white/90 rounded-lg shadow-lg p-4 animate-pulse">
              <svg
                xmlns="http://www.w3.org/2000/svg"
                width="32"
                height="32"
                viewBox="0 0 24 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
                className={cn("animate-spin text-primary mb-2")}
              >
                <path d="M21 12a9 9 0 1 1-6.219-8.56" />
              </svg>
              <p className="text-lg font-semibold">Welcome back!</p>
              <p className="text-sm text-gray-500">Logging you in...</p>
            </div>
          ) : ( */}
            {/* // Show login/signup buttons when not auto-logging in */}
            <div className="flex flex-col md:flex-row space-y-4 md:space-y-0 space-x-0 md:space-x-4 mt-10">
              {/* signup Modal */}
              <Modal>
                <ModalTrigger>
                  <div className="w-40 h-10 rounded-xl bg-white text-black border border-black text-sm flex justify-center items-center">
                    Sign up
                  </div>
                </ModalTrigger>
                <ModalBody>
                  <ModalContent>
                    <h4 className="text-lg md:text-2xl text-neutral-600 dark:text-neutral-100 font-bold text-center mb-8">
                      Sign Up
                    </h4>
                    <SignUp />
                  </ModalContent>
                </ModalBody>
              </Modal>
              {/* signin Modal */}
              <Modal>
                <ModalTrigger>
                  <div className="w-40 h-10 rounded-xl bg-primary text-primary-foreground border dark:border-white border-transparent text-sm cursor-pointer flex justify-center items-center">
                    Login
                  </div>
                </ModalTrigger>
                <ModalBody>
                  <ModalContent>
                    <h4 className="text-lg md:text-2xl text-neutral-600 dark:text-neutral-100 font-bold text-center mb-8">
                      Sign In
                    </h4>
                    {forgotPassword ? (
                      <ForgotPassword setForgotPassword={setForgotPassword} />
                    ) : (
                      <Login setForgotPassword={setForgotPassword} />
                    )}
                  </ModalContent>
                </ModalBody>
              </Modal>
            </div>
          {/* )} */}
        </div>
      </div>
      <FeaturesSectionDemo />
      {/* Infinite scrolling agents */}
      <div className="w-full flex h-auto items-center bg-gray-300">
        <div className="flex w-full animate-marquee space-x-20">
          {[
            Crawleragent,
            DataanalyzerAgent,
            DocumentSummarizerAgent,
            MetadataCrawlerAgent,
            TranslatorAgent,
            ResearcherAgent,
            Crawleragent,
            DataanalyzerAgent,
            DocumentSummarizerAgent
          ].map((image, index) => (
            <Image key={index} src={image} alt={`Logo ${index + 1}`} className="w-14 h-14 rounded-full" priority />
          ))}
        </div>
      </div>
    </div>
  );
}
