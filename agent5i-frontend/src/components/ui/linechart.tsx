import React from "react";
import { Line } from "react-chartjs-2";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  LineElement,
  PointElement,
  Title,
  Tooltip,
  Legend,
  Filler,
} from "chart.js";
import { useTheme } from "next-themes";

ChartJS.register(
  CategoryScale,
  LinearScale,
  LineElement,
  PointElement,
  Title,
  Tooltip,
  Legend,
  Filler
);

interface ChartTokenDataType {
  labels: string[];
  values: number[];
}

interface LineChartProps {
  chartTokenData: ChartTokenDataType;
}

const LineChart: React.FC<LineChartProps> = ({ chartTokenData }) => {
  const lineChartData = {
    labels: chartTokenData.labels,
    datasets: [
      {
        label: "Tokens Used",
        data: chartTokenData.values,
        fill: true,
        borderColor: "#4B8BF9",
        tension: 1,
        borderWidth: 2,
        pointBackgroundColor: "#4B8BF9",
        pointBorderColor: "#fff",
        pointBorderWidth: 2,
        pointRadius: 5,
      },
    ],
  };

  const {theme} = useTheme();

  const options = {
    responsive: true,
    maintainAspectRatio: true,
    plugins: {
      title: {
        display: true,
        text:"Token Used",
        font: {
          size: 24,
          weight: "bold" as const,
        },
        color: theme === "dark"? "#fff" : "#333",
      },
      legend: {
        position: "top" as const,
        labels: {
          font: {
            size: 14,
          },
          color:theme === "dark"? "#fff" : "#333",
        },
      },
      tooltip: {
        backgroundColor: "rgba(0, 0, 0, 0.8)",
        titleColor: "#fff",
        bodyColor: "#fff",
        borderColor: "rgba(255, 255, 255, 0.3)",
        borderWidth: 1,
      },
    },
    scales: {
      y: {
        beginAtZero: true,
        border:{
          color: theme === "dark"? "rgba(255, 255, 255, .8)" :  "rgba(200, 200, 200, 0.2)",
        },
        grid: {
          color:  theme === "dark"? "rgba(255, 255, 255, .8)" :  "rgba(200, 200, 200, 0.2)",
          borderDash: [5, 5],
          display: false,
        },
        ticks: {
          font: {
            size: 14,
          },
          color: theme === "dark"? "#fff" : "#333",
        },
      },
      x: {
        beginAtZero: true,
        border:{
          color: theme === "dark"? "rgba(255, 255, 255, .8)" :  "rgba(200, 200, 200, 0.2)",
        },
        grid: {
          color:  theme === "dark"? "rgba(255, 255, 255, .8)" :  "rgba(200, 200, 200, 0.2)",
          display: false,
        },
        ticks: {
          font: {
            size: 14,
          },
          color: theme === "dark"? "#fff" : "#333",
        },
      },
    },
    animation: {
      duration: 800,
      easing: "easeInOutQuad" as const,
    },
  };

  return (
    <div className="w-full h-full relative">
      <Line data={lineChartData} options={options} />
    </div>
  );
};

export default LineChart;