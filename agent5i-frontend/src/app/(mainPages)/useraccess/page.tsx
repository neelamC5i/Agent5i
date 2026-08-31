"use client";
import React, { useEffect, useState } from "react";
import { getConnectorStatus, getOutlookAuthUrl, getProfileData, getUserTokenData, getUserData } from "@/app/services/profile";
import { ProfileData, User_Token, user } from "../../../../types/profile";
import Barchart from "@/components/ui/barchart";
import LineChart from "@/components/ui/linechart";
import Piechart from "@/components/ui/piechart";
import UserInfoCard from "@/components/usercard/usercard";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import LLMConnectionsTable from "./llm-connections/llm-connections-table";
import { Button } from "@/components/ui/button";
import { useToast } from "@/hooks/use-toast";

const ProfilePage = () => {
  const { toast } = useToast();
  const [recipes, setRecipes] = useState<ProfileData | null>(null);
  const [tokendata, setTokendata] = useState<User_Token | null>(null);
  const [userinfo, setUserInfo] = useState<user | null>(null);
  const [showRecipeData] = useState(true);
  const [activeTab, setActiveTab] = useState("profile");
  const [isConnectingOutlook, setIsConnectingOutlook] = useState(false);
  const [isCheckingOutlookStatus, setIsCheckingOutlookStatus] = useState(false);
  const [outlookConnector, setOutlookConnector] = useState<any>(null);

  const parseOutlookConnectionStatus = (response: any): any | null => {
    const root = response?.data ?? response;

    if (Array.isArray(root)) {
      return root.find((connector: any) => {
        const name = String(connector?.connector ?? "").toLowerCase();
        return name.includes("outlook") || name.includes("microsoft");
      }) || null;
    }

    if (Array.isArray(root?.connectors)) {
      return (
        root.connectors.find((connector: any) => {
          const name = String(connector?.name ?? connector?.connector ?? connector?.provider ?? "").toLowerCase();
          return name.includes("outlook") || name.includes("microsoft");
        }) || null
      );
    }

    return null;
  };

  const fetchOutlookConnectionStatus = async () => {
    setIsCheckingOutlookStatus(true);
    try {
      const response = await getConnectorStatus();
      const connector = parseOutlookConnectionStatus(response);
      setOutlookConnector(connector);
    } catch (error) {
      setOutlookConnector(null);
    } finally {
      setIsCheckingOutlookStatus(false);
    }
  };

  useEffect(() => {
    getProfileData()
      .then((response) => {
        if (response) setRecipes(response.data);
        else console.error("Unexpected response format: ", response);
      })
      .catch((error) => console.error("Error fetching profile data: ", error));

    getUserTokenData()
      .then((response) => {
        if (response) setTokendata(response.data);
        else console.error("Unexpected response format: ", response);
      })
      .catch((error) => console.error("Error fetching token data: ", error));

    getUserData()
      .then((response) => {
        if (response) setUserInfo(response.data);
        else console.error("Unexpected response format: ", response);
      })
      .catch((error) => console.error("Error fetching token data: ", error));

    fetchOutlookConnectionStatus();
  }, []);

  useEffect(() => {
    if (activeTab === "connections") {
      fetchOutlookConnectionStatus();
    }
  }, [activeTab]);

  const chartTokenData = {
    labels: tokendata?.user_token_usage_history.map((item) => item.reset_time.split("T")[0]) ?? [],
    values: tokendata?.user_token_usage_history.map((item) => item.tokens_used) ?? []
  };

  const chartRecipeData = recipes?.recipe_data ?? [];

  const getNextSundayAt9PM = () => {
    const today = new Date();
    const dayOfWeek = today.getDay();
    const daysUntilSunday = (7 - dayOfWeek) % 7;
    const nextSunday = new Date(today.setDate(today.getDate() + daysUntilSunday));

    // Set the time to 9 PM
    nextSunday.setHours(21, 0, 0, 0);

    return nextSunday.toLocaleString(); // Returns a string like "12/8/2024, 9:00:00 PM"
  };

  const handleConnectOutlook = async () => {
    setIsConnectingOutlook(true);
    try {
      const response = await getOutlookAuthUrl("/");
      const authUrl = response?.auth_url || response?.url || response?.data?.auth_url;

      if (!authUrl || typeof authUrl !== "string") {
        throw new Error("Outlook auth URL not found in response");
      }

      const win = window.open(authUrl, "_blank", "noopener,noreferrer");
      if (!win) {
        toast({
          title: "Popup blocked",
          description: "Please allow popups for this site and try again.",
          variant: "destructive"
        });
      } else {
        toast({
          title: "Outlook flow started",
          description: "Complete authentication in the new tab, then refresh status here."
        });
      }
    } catch (error) {
      toast({
        title: "Connection failed",
        description: "Unable to start Outlook connection flow.",
        variant: "destructive"
      });
    } finally {
      setIsConnectingOutlook(false);
      fetchOutlookConnectionStatus();
    }
  };

  return (
    <div className="min-h-screen p-6">
      <Tabs defaultValue="profile" className="w-full" onValueChange={setActiveTab} value={activeTab}>
        <TabsList className="w-full">
          <TabsTrigger value="profile" className="flex-1 font-semibold text-center">
            User Profile
          </TabsTrigger>
          <TabsTrigger value="connections" className="flex-1 font-semibold text-center">
            Connections
          </TabsTrigger>
        </TabsList>

        <TabsContent value="profile">
          <div className="bg-card shadow-md rounded-lg p-4 mb-6 mt-2">
            <h1 className="text-3xl font-bold text-center text-primary">User Access</h1>
          </div>
          <UserInfoCard userinfo={userinfo}></UserInfoCard>

          <div className="bg-card shadow-md rounded-lg p-4 mb-6 mt-2">
            <h1 className="text-3xl font-bold text-center text-primary">Profile Overview</h1>
          </div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            {/* Left Section */}
            <div className=" rounded-lg shadow p-6">
              <h2 className="text-2xl font-semibold mb-4 text-primary">Summary</h2>
              {recipes && recipes.all_recipe ? (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-6">
                  {[
                    {
                      label: "Maximum Execution",
                      value: tokendata?.user_access_data[0].max_executions
                    },
                    {
                      label: "Execution Left",
                      value:
                        tokendata?.user_access_data?.[0]?.max_executions &&
                        tokendata?.user_access_data?.[0]?.executions_used
                          ? tokendata.user_access_data[0].max_executions - tokendata.user_access_data[0].executions_used
                          : "N/A"
                    },
                    {
                      label: "Total AgentFlows",
                      value: recipes.all_recipe.total_recipes
                    },
                    {
                      label: "Total Execution Count",
                      value: recipes.all_recipe.total_executions
                    },
                    {
                      label: "Total Passed",
                      value: recipes.all_recipe.total_passed
                    },
                    {
                      label: "Total Failed",
                      value: recipes.all_recipe.total_failed
                    },
                    {
                      label: "Next Reset Cycle",
                      value: getNextSundayAt9PM() // Dynamically calculate next Sunday at 9 PM
                    }
                  ].map(({ label, value }, index) => (
                    <div
                      key={index}
                      className="bg-primary-foreground rounded-lg p-4 text-center shadow hover:shadow-lg transition-all duration-300 border border-transparent hover:border-purple-500 "
                    >
                      <h3 className="text-lg font-medium text-primary">{label}</h3>
                      <p className="text-xl font-bold text-primary mt-2">
                        {label === "Next Reset Cycle" ? (
                          <span className="text-2xl font-extrabold">{value}</span> // Make this bigger
                        ) : (
                          value
                        )}
                      </p>
                    </div>
                  ))}
                </div>
              ) : (
                <p>Loading Data...</p>
              )}
            </div>

            {/* Right Section */}
            <div className="bg-primary-foreground rounded-lg shadow p-6">
              <div className="text-primary">
                Top 5 AgentFlow at a Glance
                <Barchart data={showRecipeData ? chartRecipeData : chartTokenData} showRecipeData={showRecipeData} />
              </div>
            </div>

            <div className="bg-primary-foreground rounded-lg shadow p-6">
              <Piechart
                tokensAllocated={tokendata?.user_access_data[0].max_tokens ?? 0}
                tokensConsumed={tokendata?.user_access_data[0].tokens_used ?? 0}
              />
            </div>

            <div className="bg-primary-foreground rounded-lg shadow p-6">
              <div>
                <LineChart chartTokenData={chartTokenData} />
              </div>
            </div>
          </div>
        </TabsContent>

        <TabsContent value="connections">
          <div className="bg-card shadow-md rounded-lg p-4 mb-6">
            <h1 className="text-3xl font-bold text-center text-primary">Connections</h1>
          </div>

          {/* Outlook Connection */}
          <div className="bg-card shadow-md rounded-lg p-4 mb-6">
            <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
              <div>
                <h2 className="text-xl font-bold text-primary">Outlook Connection</h2>
                <p className="text-sm text-muted-foreground mt-1">
                  Connect your Outlook account to let agents access permitted Outlook resources.
                </p>
                <div className="text-sm mt-2 space-y-1">
                  <p>
                    Status:{" "}
                    <span className="font-semibold text-primary">
                      {isCheckingOutlookStatus
                        ? "Checking..."
                        : outlookConnector?.connected
                          ? "Connected"
                          : outlookConnector === null && !isCheckingOutlookStatus
                            ? "Not Connected"
                            : "Unknown"}
                    </span>
                  </p>
                  {outlookConnector?.account_email && (
                    <p className="text-xs text-muted-foreground">Account: {outlookConnector.account_email}</p>
                  )}
                  {outlookConnector?.expires_at && (
                    <p className="text-xs text-muted-foreground">
                      Expires: {new Date(outlookConnector.expires_at).toLocaleDateString()}
                    </p>
                  )}
                </div>
              </div>
              <div className="flex gap-2">
                <Button
                  onClick={fetchOutlookConnectionStatus}
                  disabled={isCheckingOutlookStatus}
                  variant="outline"
                >
                  {isCheckingOutlookStatus ? "Refreshing..." : "Refresh Status"}
                </Button>
                <Button
                  onClick={handleConnectOutlook}
                  disabled={isConnectingOutlook}
                  className="bg-primary hover:text-secondarybackground"
                >
                  {isConnectingOutlook ? "Connecting..." : outlookConnector?.connected ? "Reconnect Outlook" : "Connect Outlook"}
                </Button>
              </div>
            </div>
          </div>

          {/* LLM Connections */}
          <div className="bg-card shadow-md rounded-lg p-4 mb-6">
            <h2 className="text-xl font-bold text-primary mb-4">LLM Providers</h2>
            <LLMConnectionsTable />
          </div>
        </TabsContent>
      </Tabs>
    </div>
  );
};

export default ProfilePage;
