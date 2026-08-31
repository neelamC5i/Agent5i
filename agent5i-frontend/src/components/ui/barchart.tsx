import React from "react";
import { Bar } from "react-chartjs-2";
import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend } from "chart.js";
import { useTheme } from "next-themes";

// Register chart.js components
ChartJS.register(CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend);

interface RecipeData {
  recipe_id: number;
  recipe_name: string;
  execution_count: number;
  avg_recipe_execution_time: number;
  failed_count: number;
  completion_count: number;
  tokens_used: number;
}

interface TokenHistoryData {
  labels: string[];
  values: number[];
}

interface BarChartProps {
  data: TokenHistoryData | RecipeData[];
  showRecipeData: boolean;
}

const Barchart: React.FC<BarChartProps> = ({ data, showRecipeData }) => {
  const topRecipes = showRecipeData
    ? (data as RecipeData[]).sort((a, b) => b.execution_count - a.execution_count).slice(0, 5)
    : [];

  const truncate = (str: string, maxLength: number) => (str.length > maxLength ? `${str.slice(0, maxLength)}...` : str);

  const { theme } = useTheme();

  const colors = ["#FF6384", "#36A2EB", "#FFCE56", "#4BC0C0", "#9966FF", "#FF9F40"];

  const chartData = {
    labels: showRecipeData
      ? topRecipes.map((recipe) => truncate(recipe.recipe_name, 15)) // Truncate long names
      : (data as TokenHistoryData).labels ?? [],
    datasets: [
      {
        label: showRecipeData ? "AgentFlow Tokens Used" : "Tokens Used",
        data: showRecipeData
          ? topRecipes.map((recipe) => recipe.execution_count)
          : (data as TokenHistoryData).values ?? [],
        backgroundColor: colors.slice(0, topRecipes.length || colors.length),
        hoverBackgroundColor: colors.slice(0, topRecipes.length || colors.length).map((color) => `${color}B3`),
        borderColor: colors.map((color) => `${color}80`),
        borderWidth: 2,
        borderRadius: 8,
        barPercentage: 0.6,
        categoryPercentage: 0.8
      }
    ]
  };

  const options = {
    responsive: true,
    maintainAspectRatio: true,
    plugins: {
      title: {
        display: true,
        text: showRecipeData ? "Top AgentFlow by Execution Count" : "Tokens Used",
        font: {
          size: 24,
          weight: "bold" as const
        },
        color: theme === "dark" ? "#fff" : "#333"
      },
      legend: {
        position: "top" as const,
        labels: {
          font: {
            size: 14
          },
          color: theme === "dark" ? "#fff" : "#333"
        }
      },
      tooltip: {
        backgroundColor: "rgba(0, 0, 0, 0.8)",
        titleColor: "#fff",
        bodyColor: "#fff",
        borderColor: "rgba(255, 255, 255, 0.3)",
        borderWidth: 1,
        callbacks: {
          title: (tooltipItems: any[]) => {
            // Show full recipe name in tooltip
            return showRecipeData ? topRecipes[tooltipItems[0].dataIndex].recipe_name : tooltipItems[0].label;
          },
          label: (tooltipItem: any) => {
            if (showRecipeData) {
              const recipe = topRecipes[tooltipItem.dataIndex];
              return `Execution Count: ${recipe.execution_count}\nAvg Time: ${recipe.avg_recipe_execution_time}s\nTokens Used: ${recipe.tokens_used}`;
            } else {
              return `${tooltipItem.raw} Tokens`;
            }
          }
        }
      }
    },

    scales: {
      y: {
        beginAtZero: true,

        border: {
          color: theme === "dark" ? "rgba(255, 255, 255, .8)" : "rgba(200, 200, 200, 0.2)"
        },
        grid: {
          color: theme === "dark" ? "rgba(255, 255, 255, .8)" : "rgba(200, 200, 200, 0.2)",
          borderDash: [5, 5]
        },
        ticks: {
          font: {
            size: 14
          },
          color: theme === "dark" ? "#fff" : "#333"
        }
      },
      x: {
        border: {
          color: theme === "dark" ? "rgba(255, 255, 255, .8)" : "rgba(200, 200, 200, 0.2)"
        },
        grid: {
          color: theme === "dark" ? "rgba(255, 255, 255, .8)" : "rgba(200, 200, 200, 0.2)",
          display: false
        },
        ticks: {
          font: {
            size: 14
          },
          color: theme === "dark" ? "#fff" : "#333"
        }
      }
    },
    animation: {
      duration: 800,
      easing: "easeInOutQuad" as const
    }
  };

  return (
    <div className="w-full h-full relative">
      <Bar data={chartData} options={options} />
    </div>
  );
};

export default Barchart;
