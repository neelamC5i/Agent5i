"use client";
import { getDashboard } from "@/app/services/dashboard";
import { Card } from "@/components/ui/card";
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectLabel,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
//   DropdownMenuLabel,
//   DropdownMenuSeparator,
  DropdownMenuGroup,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";
import {
  Sheet,
  SheetContent,
//   SheetDescription,
//   SheetHeader,
//   SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
// import Edit from "../icons/edit";
import ThreeDots from "../icons/threedots";
import React, { useEffect, useState } from "react";
import { Data, InputField } from "../../../types/dashboard";
import { Checkbox } from "@/components/ui/checkbox";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";
import { Toaster } from "@/components/ui/toaster";
import { PlaygroundProps } from "../../../types/playground";

type cardsstate = {
  isAddAgent: boolean;
  selectedValue: string | null;
  selectedPropmt: string | null;
  selectedInputs: InputField[];
  enteredValues: Record<string, string>;
};
const RecipePlayground = ({ recipeName }: PlaygroundProps) => {
  const { toast } = useToast();
  const [data, setData] = useState<Data[]>([]);
  const [isOptionSelected, setIsOptionSelected] = useState(false);
  const [showSuggestions, setShowSuggestions] = useState<number | null | any>(
    null,
  );
  const [sheetOpenIndex, setSheetOpenIndex] = useState<number | null>(null);

  useEffect(() => {
    getDashboard().then((response) => {
      setData(response);
    });
  }, []);

  const [cards, setCards] = useState<cardsstate[]>([
    {
      isAddAgent: true,
      selectedValue: null,
      selectedInputs: [],
      enteredValues: {},
      selectedPropmt: null,
    },
  ]);
  const addNewCard = (index: number) => {
    if (isOptionSelected === true) {
      const newCard = {
        isAddAgent: true,
        selectedValue: null,
        selectedInputs: [],
        enteredValues: {},
        selectedPropmt: null,
      };
      const updatedCards = [...cards];
      updatedCards.splice(index + 1, 0, newCard);
      setCards(updatedCards);
      setIsOptionSelected(false);
    } else {
      toast({
        title: "Something went wrong!",
        description: "Please select an option.",
        variant: "destructive",
        duration: 2000
      });
    }
  };
  const handleToggle = (index: number, name: string) => {
    const updatedCards = [...cards];
    if (name === "agent") {
      updatedCards[index].isAddAgent = true;
    } else if (name === "tool") {
      updatedCards[index].isAddAgent = false;
    }
    setCards(updatedCards);
  };
  const handleSelect = (index: number, value: string) => {
    setIsOptionSelected(true);
    const updatedCards = [...cards];
    const selectedGroup = data.find((group) =>
      group.agents.some((age: any) => age.name === value),
    );
    const selectedAgent = selectedGroup?.agents.find(
      (age: any) => age.name === value,
    );
    if (selectedAgent) {
      updatedCards[index].selectedValue = value;
      updatedCards[index].selectedInputs = selectedAgent.input_params;
      setCards(updatedCards);
      setSheetOpenIndex(index);
    }
  };
  const handleSelectPrompt = (index: number, value: string) => {
    const updatedCards = [...cards];
    updatedCards[index].selectedPropmt = value;
    setCards(updatedCards);
  };

  const handleInputFocus = (cardIndex: number) => {
    setShowSuggestions(cardIndex);
  };
  const handleInputChange = (
    cardIndex: number,
    inputName: string,
    value: string,
  ) => {
    const updatedCards = [...cards];
    updatedCards[cardIndex].enteredValues[inputName] = value;
    // Hiding suggestions when typing something new
    const previousSuggestions = getPreviousCardValues(cardIndex);
    if (previousSuggestions.some((suggestion) => suggestion.includes(value))) {
      setShowSuggestions(cardIndex);
    } else {
      setShowSuggestions(null);
    }
    setCards(updatedCards);
  };
  const getPreviousCardValues = (cardIndex: number) => {
    const suggestions: string[] = [];
    // Looping through previous cards
    for (let i = 0; i < cardIndex; i++) {
      const card = cards[i];
      Object.keys(card.enteredValues).forEach((name) => {
        const input = card.selectedInputs.find((input) => input.name === name);
        if (input && input.field_type === "text" && card.enteredValues[name]) {
          suggestions.push(card.enteredValues[name]);
        }
      });
    }
    return suggestions;
  };

  const handleSuggestionClick = (
    index: number,
    inputName: string,
    suggestion: string,
  ) => {
    const updatedCards = [...cards];
    updatedCards[index].enteredValues[inputName] = suggestion;
    setShowSuggestions(false);
    setCards(updatedCards);
  };

  return (
		<div
			className="ml-64 mt-4 max-h-auto bg-white p-4 rounded-sm"
			style={{ minHeight: "calc(100vh - 150px)" }}
		>
			<Toaster />
			<div className="flex justify-center flex-col">
				<div className="text-secondarybackground font-bold text-xl border-b">
					{recipeName}
				</div>
				<Button size={"sm"} className="fixed flex right-5 top-20 px-8">
					Save
				</Button>
				<div className="workflow flex flex-col relative mt-5  w-[70%]">
					{cards.map((card, index) => (
						<div
							key={index}
							className="relative flex flex-col items-center"
						>
							<Card
								key={index}
								className="w-full relative z-10 border-l-primary border-l-8 bg-[#FBF5FF] flex flex-row gap-2 rounded-sm"
							>
								<div className="flex space-x-4 text-xs justify-between p-1.5 w-[12%]">
									<div className=" flex flex-col gap-2">
										<div className="flex items-center">
											<Checkbox
												id={`add-agent-${index}`}
												name="agent"
												checked={card.isAddAgent}
												onClick={() =>
													handleToggle(index, "agent")
												}
												className="mr-2"
											/>
											<label
												htmlFor={`add-agent-${index}`}
											>
												Add Agent
											</label>
										</div>
										<div className="flex items-center">
											<Checkbox
												id={`add-tool-${index}`}
												name="tool"
												checked={!card.isAddAgent}
												onClick={() =>
													handleToggle(index, "tool")
												}
												className="mr-2"
											/>
											<label
												htmlFor={`add-tool-${index}`}
											>
												Add Tool
											</label>
										</div>
									</div>
								</div>
								<Select
									onValueChange={(value) =>
										handleSelect(index, value)
									}
								>
									<SelectTrigger className="w-full text-xs rounded-none border-y-0 border-x">
										<SelectValue placeholder="Select an Option" />
									</SelectTrigger>
									<SelectContent>
										{card.isAddAgent
											? data?.map((agentGrp, i) => (
													<SelectGroup key={i}>
														<SelectLabel>
															{agentGrp.label}
														</SelectLabel>
														{agentGrp.agents.map(
															(agent, idx) => (
																<SelectItem
																	key={`${i}-${idx}`}
																	value={
																		agent.name
																	}
																>
																	{agent.name}
																</SelectItem>
															)
														)}
													</SelectGroup>
											  ))
											: data?.map((toolGrp, i) => (
													<SelectGroup key={i}>
														<SelectLabel>
															{toolGrp.label}
														</SelectLabel>
														{toolGrp.agents.map(
															(tool, idx) => (
																<SelectItem
																	key={`${i}-${idx}`}
																	value={
																		tool.name
																	}
																>
																	{tool.name}
																</SelectItem>
															)
														)}
													</SelectGroup>
											  ))}
									</SelectContent>
								</Select>
								<DropdownMenu>
									<DropdownMenuTrigger>
										<ThreeDots className="w-6 h-6 items-center my-auto"></ThreeDots>
									</DropdownMenuTrigger>
									<DropdownMenuContent className="w-auto h-auto">
										<DropdownMenuGroup>
											<DropdownMenuItem className="text-xs">
												Execute
											</DropdownMenuItem>
											<DropdownMenuItem
												className="text-xs"
												onClick={() =>
													setSheetOpenIndex(index)
												}
											>
												{/* <Edit className='w-3 h-2'></Edit> */}
												Edit
											</DropdownMenuItem>
										</DropdownMenuGroup>
									</DropdownMenuContent>
								</DropdownMenu>
								{sheetOpenIndex === index && (
									<Sheet
										open={sheetOpenIndex === index}
										onOpenChange={() =>
											setSheetOpenIndex(null)
										}
									>
										<SheetTrigger asChild>
											<Button className="hidden"></Button>
										</SheetTrigger>
										<SheetContent className=" gap-4">
											<Select
												onValueChange={(value) =>
													handleSelectPrompt(
														index,
														value
													)
												}
											>
												<label className="text-sm">
													Select Model
												</label>
												<SelectTrigger className="w-full">
													<SelectValue placeholder="Select an option" />
												</SelectTrigger>
												<SelectContent>
													<SelectGroup>
														<SelectLabel>
															Select an Option
														</SelectLabel>
														<SelectItem value="option1">
															GPT
														</SelectItem>
														<SelectItem value="option2">
															GPT 4o
														</SelectItem>
														<SelectItem value="option3">
															GPT 4o-mini
														</SelectItem>
													</SelectGroup>
												</SelectContent>
											</Select>

											{card.selectedValue && (
												<div>
													{card.selectedInputs?.map(
														(input, inputIdx) => (
															<div key={inputIdx}>
																<div className="relative">
																	{input.field_type ===
																		"text" && (
																		<div>
																			<label className="text-sm">
																				Inputs
																			</label>
																			<Input
																				type="text"
																				placeholder={
																					input.name
																				}
																				value={
																					card
																						.enteredValues[
																						input
																							.name
																					] ||
																					""
																				}
																				onFocus={() =>
																					handleInputFocus(
																						index,
																						// input.name
																					)
																				}
																				onChange={(
																					e
																				) =>
																					handleInputChange(
																						index,
																						input.name,
																						e
																							.target
																							.value
																					)
																				}
																			/>
																			{/* Suggestions Dropdown */}
																			{showSuggestions ===
																				index && (
																				<div className="absolute bg-white border mt-1 w-full z-20">
																					{input.field_type ===
																						"text" &&
																						getPreviousCardValues(
																							index,
																							// input.name
																						).map(
																							(
																								suggestion,
																								sIdx
																							) => (
																								<div
																									key={
																										sIdx
																									}
																									className="cursor-pointer p-2 hover:bg-gray-200"
																									onClick={() =>
																										handleSuggestionClick(
																											index,
																											input.name,
																											suggestion
																										)
																									}
																								>
																									{
																										suggestion
																									}
																								</div>
																							)
																						)}
																				</div>
																			)}
																		</div>
																	)}
																	{input.field_type ===
																		"file" && (
																		<div>
																			<label>
																				Inputs
																			</label>
																			<Input
																				type="file"
																				onChange={(
																					e
																				) =>
																					handleInputChange(
																						index,
																						input.name,
																						(e
																							.target
																							.files &&
																							e
																								.target
																								.files[0]
																								?.name) ||
																							""
																					)
																				}
																			/>
																		</div>
																	)}
																</div>
															</div>
														)
													)}
												</div>
											)}
											<div>
												<label className="text-sm">
													Prompt
												</label>
												<Input
													type="text"
													placeholder="Give the model instructions and context"
													value=""
												/>
											</div>
										</SheetContent>
									</Sheet>
								)}
							</Card>
							{index < cards.length - 1 && (
								<div className="w-px h-8 bg-gray-400 z-0"></div>
							)}
							{/* {index < cards.length - 1 && (
                <button
                  className='w-8 h-8 rounded-full bg-primary text-white flex items-center justify-center'
                    onClick={() => addNewCard(index)}
                >
                  +
                </button>
              )} */}
							{/* {index < cards.length - 1 && (
                <div className='h-6 border-l border-gray-300'></div>
              )} */}
						</div>
					))}
					<Button
						variant={"outline"}
						onClick={() => addNewCard(cards.length - 1)}
						className="flex items-center mx-auto mt-3 h-8"
					>
						+
					</Button>
				</div>
			</div>
		</div>
  );
};

export default RecipePlayground;
