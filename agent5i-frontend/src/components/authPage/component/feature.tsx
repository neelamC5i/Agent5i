"use client";
import { cn } from "@/lib/utils";

import AgenBuilderIcon from "@/components/icons/agentBuilderIcon";
import { MonitorCheck, TimerIcon, WorkflowIcon } from "lucide-react";

export function FeaturesSectionDemo() {
  const features = [
    {
      title: "Build Your Custom AI Agents ",
      description:
        "Create personalized AI agents on a powerful, flexible platform. Use intuitive tools and templates to design agents that automate tasks, streamline workflows, and solve problems. Whether for business or creativity, this platform empowers you to harness AI’s potential and build solutions tailored to your unique needs.",
      icon: <AgenBuilderIcon className="w-10 h-10 text-primary" />
    },
    {
      title: "Create AgentFlow and Automate with AI-Powered Agents and Tools",
      description:
        "Craft personalized AgentFlows using AI-powered agents and tools to automate processes seamlessly. Leverage customizable templates and advanced automation features to create efficient workflows tailored to your specific needs. This platform enables effortless task management, saving time and optimizing productivity while ensuring smooth execution of complex automation tasks.",
      icon: <WorkflowIcon className="w-10 h-10 text-primary" />
    },
    {
      title: "Activate AgentFlows with Triggers or Scheduled Actions",
      description:
        "Easily activate recipes using triggers or scheduled actions. Set conditions based on events like new emails, leads, or other activities to initiate workflows automatically. Alternatively, schedule actions for precise timing, ensuring your automation runs exactly when you need it, enhancing efficiency and responsiveness in your operations.",
      icon: <TimerIcon className="w-10 h-10 text-primary" />
    },
    {
      title: "Monitor and Debug",
      description:
        "Monitor and debug AI workflows with access to temporary logs of conversations and executions. Review each step, interact with workflows when human-in-the-loop is enabled, and quickly identify issues. Activate recipes using triggers or scheduled actions for seamless automation, ensuring smooth execution and optimizing productivity through efficient monitoring.",
      icon: <MonitorCheck className="w-10 h-10 text-primary" />
    }
  ];
  return (
    <div className=" bg-gray-300">
      <h2 className="p-2  text-xl md:text-4xl font-bold text-neutral-800  font-sans">Our Features</h2>
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4  relative z-10 w-full py-10 px-2 h-[500px]">
        {features.map((feature, index) => (
          <Feature key={feature.title} {...feature} index={index} />
        ))}
      </div>
    </div>
  );
}

const Feature = ({
  title,
  description,
  icon,
  index
}: {
  title: string;
  description: string;
  icon: React.ReactNode;
  index: number;
}) => {
  return (
    <div
      className={cn(
        "flex flex-col lg:border-r  py-10 relative group/feature dark:border-neutral-800 ",
        (index === 0 || index === 4) && "lg:border-l dark:border-neutral-800",
        index < 4 && "lg:border-b dark:border-neutral-800"
      )}
    >
      {index < 4 && (
        <div className="opacity-0 group-hover/feature:opacity-100 transition duration-200 absolute inset-0 h-full w-full bg-gradient-to-t from-neutral-100 dark:from-neutral-800 to-transparent pointer-events-none" />
      )}
      {index >= 4 && (
        <div className="opacity-0 group-hover/feature:opacity-100 transition duration-200 absolute inset-0 h-full w-full bg-gradient-to-b from-neutral-100 dark:from-neutral-800 to-transparent pointer-events-none" />
      )}
      <div className="mb-4 relative z-10 px-10 text-neutral-600 dark:text-neutral-400">{icon}</div>
      <div className="text-lg font-bold mb-2 relative z-10 px-10">
        <div className="absolute left-0 inset-y-0 h-6 group-hover/feature:h-8 w-1 rounded-tr-full rounded-br-full bg-neutral-300 dark:bg-neutral-700 group-hover/feature:bg-blue-500 transition-all duration-200 origin-center" />
        <span className="group-hover/feature:translate-x-2 transition duration-200 inline-block text-neutral-800 dark:text-neutral-100">
          {title}
        </span>
      </div>
      <p className="text-sm text-neutral-600 dark:text-neutral-300 max-w-xs relative z-10 px-10">{description}</p>
    </div>
  );
};

// const data = [
//   {
//     category: "Agent",
//     title: "Build Your Custom AI Agents on a Dynamic Platform",
//     src: AgentHub.src,
//     content: <DummyContent />
//   },
//   {
//     category: "Recipe",
//     title: "Create Recipes and Automate with AI-Powered Agents and Tools",
//     src: AgentHub.src,
//     content: <DummyContent />
//   },
//   {
//     category: "Trigger",
//     title: "Effortless Automation: Activate Recipes with Triggers or Scheduled Actions",
//     src: AgentHub.src,
//     content: <DummyContent />
//   },

//   {
//     category: "Monitoring",
//     title: "Monitor and Debug: Temporary Logs for AI Workflows and Conversations.",
//     src: AgentHub.src,
//     content: <DummyContent />
//   }
// ];
