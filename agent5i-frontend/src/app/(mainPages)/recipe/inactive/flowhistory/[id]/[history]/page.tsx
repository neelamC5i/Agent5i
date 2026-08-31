"use client"
import HistoryNodeFlow from '@/app/(mainPages)/recipe/component/history/historyNodeFlow';
import { getRecipeHistory } from '@/app/services/recipe';
import React, { useEffect, useState } from 'react'

const Page = ({ params }: { params: { history: string, id: string } }) => {
    const [selectedHistory, setSelectedHistory] = useState<any>(null);
    useEffect(() => {
        getRecipeHistory(params?.id)
            .then((response) => {
                if (Array.isArray(response)) {
                    const currentHistory = response.filter((item) => item?.id == params?.history);
                    setSelectedHistory(currentHistory[0]);
                }
            })
            .catch((error) => {
                console.error("Error fetching recipe data:", error);
            })

    }, [params])

    return selectedHistory ?  <HistoryNodeFlow selectedHistory={selectedHistory} setSelectedRecipe={setSelectedHistory} /> : <>Loading</> 
    
}

export default Page