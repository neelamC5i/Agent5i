import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import React, { useEffect, useState } from "react";
import Notifications from "../../icons/notifications";
import { Button } from "@/components/ui/button";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import { getNotification, notificationApproval } from "@/app/services/notification";
import { ApiResponse } from "../../../../types/notifications";
import { useToast } from "@/hooks/use-toast";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
// import { Toaster } from "@/components/ui/toaster";

const Notification = () => {
  const { toast } = useToast();

  function formatDate(dateString: string) {
    const date = new Date(dateString);

    const day = String(date.getDate()).padStart(2, "0");
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const year = date.getFullYear();

    let hours = date.getHours();
    const minutes = String(date.getMinutes()).padStart(2, "0");
    const ampm = hours >= 12 ? "PM" : "AM";

    hours = hours % 12;
    hours = hours ? hours : 12;

    return `${day}-${month}-${year} | ${hours}:${minutes} ${ampm}`;
  }
  const [notifications, setNotifications] = useState<ApiResponse | null>(null);
  useEffect(() => {
    getNotification().then((response) => {
      setNotifications(response);
    });
  }, []);

  const handleButtonClick = (value: boolean, idNum: number) => {
    const raw = JSON.stringify({
      is_approved: value,
      is_opened: true
    });
    const id = idNum;

    notificationApproval(raw, id).then((response: any) => {
      getNotification().then((response) => {
        setNotifications(response);
      });
      if (value) {
        toast({
          title: "Accepted",
          description: response.message,
          variant: "success"
        });
      } else if (!value) {
        toast({
          title: "Rejected",
          description: response.message,
          variant: "destructive"
        });
      }
    });
  };

  const unreadNotifications = notifications?.data?.filter((notification) => !notification.is_opened) || [];
  const readNotifications = notifications?.data?.filter((notification) => notification.is_opened) || [];
  
  return (
    <div className="relative flex items-center justify-center">
      <Popover>
        <PopoverTrigger>
          <Notifications className="w-[28px] h-[28px] cursor-pointer " numberOfNotifications={unreadNotifications.length} />
        </PopoverTrigger>
        <PopoverContent align="end" className="z-[100] rounded-[12px] min-w-[550px] max-h-[600px] overflow-y-auto p-2">
          <div className="p-1">
            <Tabs defaultValue="unread" className="w-full">
              <TabsList  className="grid w-full grid-cols-2 mb-4">
                <TabsTrigger value="unread">
                  Unread <span className="ml-1 px-1.5 py-0.5 bg-primary text-primary-foreground text-xs rounded-full">{unreadNotifications.length}</span>
                </TabsTrigger>
                <TabsTrigger value="read">
                  Read <span className="ml-1 px-1.5 py-0.5 bg-muted text-muted-foreground text-xs rounded-full">{readNotifications.length}</span>
                </TabsTrigger>
              </TabsList>
              
              <TabsContent value="unread" className="mt-0">
                <ul className="space-y-2">
                  {unreadNotifications.length === 0 && 
                    <p className="text-center text-muted-foreground py-4">You have no new notifications</p>
                  }
                  {unreadNotifications.map((notification, index) => (
                    <div key={`unread-${index}`} className="flex gap-4 p-2 bg-accent rounded-md shadow-sm">
                      <div>
                        <Avatar className="w-10 h-10 cursor-pointer border-primary border font-semibold">
                          <AvatarFallback>{notification.sender.username.substring(0, 2).toUpperCase()}</AvatarFallback>
                        </Avatar>
                      </div>
                      <div className="w-[90%]">
                        <div>
                          <span className="font-semibold text-sm">{notification.recipe.name}</span> was shared with you by{" "}
                          <span className="font-semibold text-sm">{notification.sender.username}</span>{" "}
                        </div>
                        <div>
                          {notification?.msg && (
                            <span className="text-sm text-secondary-foreground"> {notification?.msg}</span>
                          )}
                        </div>
                        <div className="flex justify-between items-center mt-2 w-full ">
                          <div className="text-xs text-secondary-foreground">
                            <p>{formatDate(notification.request_time)}</p>
                          </div>
                          <div className="flex flex-row gap-2">
                            <Button
                              size="sm"
                              onClick={() => handleButtonClick(true, notification.id)}
                            >
                              Accept
                            </Button>
                            <Button
                              size="sm"
                              onClick={() => handleButtonClick(false, notification.id)}
                              className="text-xs rounded-md bg-gray-500"
                            >
                              Reject
                            </Button>
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </ul>
              </TabsContent>
              
              <TabsContent value="read" className="mt-0">
                <ul className="space-y-2">
                  {readNotifications.length === 0 && 
                    <p className="text-center text-muted-foreground py-4">You have no read notifications</p>
                  }
                  {readNotifications.map((notification, index) => (
                    <div key={`read-${index}`} className="flex gap-4 p-2 border border-border rounded-md">
                      <div>
                        <Avatar className="w-10 h-10 cursor-pointer border-primary border font-semibold">
                          <AvatarFallback>{notification.sender.username.substring(0, 2).toUpperCase()}</AvatarFallback>
                        </Avatar>
                      </div>
                      <div className="w-[90%]">
                        <div>
                          <span className="font-semibold text-sm">{notification.recipe.name}</span> was shared with you by{" "}
                          <span className="font-semibold text-sm">{notification.sender.username}</span>{" "}
                        </div>
                        <div>
                          {notification?.msg && (
                            <span className="text-sm text-secondary-foreground"> {notification?.msg}</span>
                          )}
                        </div>
                        <div className="flex justify-between items-center mt-2 w-full ">
                          <div className="text-xs text-secondary-foreground">
                            <p>{formatDate(notification.request_time)}</p>
                          </div>
                          <div className="text-xs px-2 py-1 rounded-md bg-muted text-muted-foreground">
                            {notification.is_approved ? "Accepted" : "Rejected"}
                          </div>
                        </div>
                      </div>
                    </div>
                  ))}
                </ul>
              </TabsContent>
            </Tabs>
          </div>
        </PopoverContent>
      </Popover>
    </div>
  );
};

export default Notification;
