import React from "react";
import {
    PieChart,
    Pie,
    Cell,
    Tooltip,
    Legend,
    ResponsiveContainer,
} from "recharts";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

interface PieChartProps {
    tokensAllocated: number;
    tokensConsumed: number;
}

const Piechart: React.FC<PieChartProps> = ({
    tokensAllocated,
    tokensConsumed,
}) => {
    const chartData = [
        {
            name: "Tokens Remaining",
            value: tokensAllocated - tokensConsumed || 0,
        },
        { name: "Tokens Consumed", value: tokensConsumed || 0 },
    ];

    const consumedPercentage =
        tokensAllocated > 0
            ? ((tokensConsumed / tokensAllocated) * 100).toFixed(2)
            : "0.00";

    const COLORS = ["#4B8BF9", "#FF5733"];

    const CustomTooltip = ({ active, payload }: any) => {
        if (active && payload && payload.length) {
            return (
                <div className="bg-white shadow-lg rounded-md p-4 border">
                    <p className="font-medium text-gray-700">
                        {payload[0].name}:{" "}
                        {payload[0].value?.toLocaleString() || "0"}
                    </p>
                    <p className="font-medium text-gray-700">
                        Percentage:{" "}
                        {((payload[0].value / tokensAllocated) * 100).toFixed(2)}%
                    </p>
                </div>
            );
        }
        return null;
    };

    return (
        <div className="w-full">
            <CardHeader>
                <CardTitle className="text-center text-xl font-semibold text-primary">
                    Token Allocation Overview
                </CardTitle>
            </CardHeader>
            <CardContent className="p-4">
                <div className="flex flex-col lg:flex-row gap-6">
                    {/* Pie Chart Section */}
                    <div className="flex-1 min-h-[400px]">
                        <ResponsiveContainer width="100%" height={400}>
                            <PieChart>
                                <Pie
                                    data={chartData}
                                    cx="50%"
                                    cy="50%"
                                    labelLine={false}
                                    outerRadius="80%"
                                    fill="#8884d8"
                                    dataKey="value"
                                    animationDuration={1000}
                                    animationEasing="ease-out"
                                >
                                    {chartData.map((entry, index) => (
                                        <Cell
                                            key={`cell-${index}`}
                                            fill={COLORS[index % COLORS.length]}
                                            stroke="white"
                                            strokeWidth={2}
                                        />
                                    ))}
                                </Pie>
                                <Tooltip content={<CustomTooltip />} />
                                <Legend
                                    layout="horizontal"
                                    verticalAlign="bottom"
                                    align="center"
                                    wrapperStyle={{ paddingTop: 16 }}
                                />
                            </PieChart>
                        </ResponsiveContainer>
                    </div>

                    {/* Divider - Only visible on desktop */}
                    <div className="hidden lg:block w-px bg-gray-300 self-stretch" />

                    {/* Stats Card */}
                    <div className="lg:w-80 flex-shrink-0">
                        <Card className="h-full">
                            <CardContent className="flex items-center justify-center h-full p-6">
                                <div className="space-y-4">
                                    <p className="text-sm font-bold text-primary">
                                        Tokens Allocated:{" "}
                                        <span className="font-bold">
                                            {(tokensAllocated || 0).toLocaleString()}
                                        </span>
                                    </p>
                                    <p className="text-sm font-bold text-primary">
                                        Tokens Consumed:{" "}
                                        <span className="font-bold">
                                            {(tokensConsumed || 0).toLocaleString()}
                                        </span>
                                    </p>
                                    <p className="text-sm font-bold text-primary">
                                        Consumption Rate: {consumedPercentage}%
                                    </p>
                                </div>
                            </CardContent>
                        </Card>
                    </div>
                </div>
            </CardContent>
        </div>
    );
};

export default Piechart;