"use client";

import React from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useRouter } from "next/navigation";
import { ArrowRight, Library, Sparkles } from "lucide-react";

const HomePage = () => {
  const router = useRouter();

  const modules = [
    {
      id: "G1",
      category: "PLANNER",
      title: "Semantic Workflow Modeling",
      description: "Capture AS-IS processes and design intelligent multi-agent architectures with governance and cost-benefit analysis.",
      features: [
        "Intelligent Multi-Agent Architecture",
        "Governance-Based Execution Framework", 
        "Semantic Cost Benefit Analysis"
      ],
      path: "/planner"
    },
    {
      id: "G2", 
      category: "LIBRARY",
      title: "Agent Assets & Trust",
      description: "Centralized repository with quality metadata, discovery, and benchmarking for reusable agents and tools.",
      features: [
        "Agent Quality & Trust Framework",
        "Semantic Agent Metadata",
        "Intelligent Discovery & Recommendations",
        "Performance Benchmarking"
      ],
      path: "/agent"
    },
    {
      id: "G3",
      category: "SDK",
      title: "Build & Test",
      description: "IDE-native development with multi-LLM abstraction, comprehensive testing, and DevOps integration.",
      features: [
        "IDE-Native Experience",
        "Multi-LLM Abstraction", 
        "Comprehensive Testing",
        "DevOps Integration"
      ],
      path: "/agentbuilder"
    },
    {
      id: "G4",
      category: "TOOLS / MCP",
      title: "Connect & Govern", 
      description: "Enterprise connector library, MCP ecosystem, versioning & lifecycle, and security & governance.",
      features: [
        "MCP Ecosystem",
        "Enterprise Connector Library",
        "Versioning & Lifecycle",
        "Security & Governance"
      ],
      path: "/tools"
    },
    {
      id: "G5",
      category: "BUILDER / ORCHESTRATOR", 
      title: "Compose & Execute",
      description: "Low-code semantic composition with multi-layered security, monitoring, and proposal-based execution patterns.",
      features: [
        "Semantic Workflow Composition",
        "LLM Model Catalog & Manager",
        "Proposal-Based Execution", 
        "Advanced Workflow Patterns"
      ],
      path: "/recipe/inactive"
    },
    {
      id: "G6",
      category: "REVIEWER / AGENTOPS",
      title: "Monitor & Optimize",
      description: "Real-time monitoring, performance analytics, automated optimization, and health & compliance dashboards.",
      features: [
        "Real-Time Monitoring",
        "Performance Analytics",
        "Automated Optimization",
        "Health & Compliance Monitoring",
        "X-Ops Integrations"
      ],
      path: "/solutions"
    }
  ];

 

  if (!modules || modules.length === 0) {
    return (
      <div className="min-h-screen bg-background p-6 flex items-center justify-center">
        <div className="text-center">
          <h1 className="text-2xl font-bold mb-4">Loading Agent5i Platform...</h1>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-background p-6">
      <div className="max-w-7xl mx-auto">
        {/* Header */}
        <div className="text-center mb-12">
          <h1 className="text-4xl font-bold text-purple-600 mb-4">
            Agent5i
          </h1>
          <p className="text-muted-foreground text-lg max-w-4xl mx-auto leading-relaxed">
            Design, orchestrate, and operate multi-agent workflows at enterprise scale. Agent5i transforms AS-IS processes into 
            governed, production-ready automations—purpose-built for marketing, supply chain, and risk management—covering 
            the full Insights Lifecycle from data to insights and insights to action.
          </p>
        </div>

        {/* Module Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {modules.map((module) => (
            <Card key={module.id} className="h-full flex flex-col shadow-lg">
              <CardHeader className="pb-4">
                <div className="flex items-center gap-3 mb-2">
                  <div className="flex items-center gap-2">
                    {/* <span className="text-primary font-bold text-lg">{module.id}</span> */}
                    <span className="text-sm text-primary font-medium">
                      {module.category}
                    </span>
                  </div>
                </div>
                <CardTitle className="text-xl font-semibold text-foreground">
                  {module.title}
                </CardTitle>
              </CardHeader>
              
              <CardContent className="flex flex-col flex-1">
                <p className="text-muted-foreground text-sm mb-4 leading-relaxed">
                  {module.description}
                </p>
                
                <div className="flex-1">
                  <ul className="space-y-2 text-sm">
                    {module.features && module.features.map((feature, index) => (
                      <li key={index} className="flex items-start gap-2">
                        <span className="w-1.5 h-1.5 bg-primary rounded-full mt-2 flex-shrink-0" />
                        <span className="text-muted-foreground">{feature}</span>
                      </li>
                    ))}
                  </ul>
                </div>
                
              </CardContent>
            </Card>
          ))}
        </div>
        
        {/* Explore Agent Library Button */}
        <div className="mt-16 text-center">
          <div className="mb-4">
            <div className="flex items-center justify-center gap-2 mb-2">
              <Sparkles className="w-5 h-5 text-primary" />
              <p className="text-muted-foreground text-sm font-medium">Ready to get started?</p>
              <Sparkles className="w-5 h-5 text-primary" />
            </div>
          </div>
          <Button 
            size="lg"
            className="bg-gradient-to-r from-primary to-primary/80 hover:from-primary/90 hover:to-primary/70  px-8 py-4 text-lg font-semibold shadow-lg hover:shadow-xl transition-all duration-300 group"
            onClick={() => router.push("/agent")}
          >
            <Library className="w-5 h-5 mr-2" />
            Explore Agent Library
            <ArrowRight className="w-5 h-5 ml-2 group-hover:translate-x-1 transition-transform duration-200" />
          </Button>
          <p className="text-xs text-muted-foreground mt-3 max-w-md mx-auto">
            Browse our collection of AI agents and find the perfect tools for your workflow
          </p>
        </div>
        
      </div>
    </div>
  );
};

export default HomePage;