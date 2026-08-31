export const UtilityNodesData = [
    {
        name: "For Loop",
        description: "Iterates over a collection of data",
        image_url: "",
        type: "for-loop-start",
        step: 0,
        interrupt: false,
        rules: [],
        outputType: [],
        input_params: [
            {
                name: "data",
                input: "",
                title: "Data",
                field_type: "text",
                placeholder: "Please enter the data",
            },
        ],
        loopingSteps: [],
        endNodeId: "",
        // Add this to indicate it needs an end node
        createsEndNode: true,
        parallel: false,
        batch_size: 5,
    },
];

// This is just for internal use, not shown in the UI
export const ForLoopEndNodeTemplate = {
    name: "For Loop End",
    description: "For Loop End",
    image_url: "",
    type: "for-loop-end",
    step: 0,
    interrupt: false,
    rules: [],
    outputType: [],
    input_params: [],
    startNodeId: "",
};

export const StickyNoteNodeTemplate = {
    name: "Sticky Note",
    image_url: "",
    type: "sticky-note",
    title: "",
    description: "",
    bgColor: "#f0f0f0",
};
