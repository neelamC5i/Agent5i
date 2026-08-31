export type RecipeSchedule = {
  schedule_id: string;
  /** Comma-separated weekday abbrevs from API, e.g. "mon,wed". Legacy: numeric "1,3". */
  day_of_week: string | null;
  hour: number;
  minute: number;
  second: number;
};

export type RecipeList = {
  name: string;
  description: string;
  id: number;
  author: Author;
  execution_method: string;
  created_on: string;
  workflow: Workflow;
  schedules: RecipeSchedule[];
  schedule: RecipeSchedule | null;
  folder: any;
};

export type Author = {
  username: string;
  first_name: string;
  last_name: string;
  email: string;
};
export type Workflow = {
  nodes: Array<Nodes>;
  /** Present on list API responses; full graph may be omitted. */
  total_nodes?: number;
};

export type Nodes = {
  id: string;
  data: Data;
  type: string;
  measured: Measured;
  position: Position;
  selected: boolean;
};

export type Data = {
  name: string;
  step: number;
  type: string;
  image_url: string;
  description: string;
  input_params: Array<InputParams>;
  output_params: Array<OutputParams>;
};

export type InputParams = {
  name: string;
  input: string;
  title: string;
  field_type: string;
  placeholder: string;
};

export type OutputParams = {
  field_type: string;
  format?: string;
};

export type Measured = {
  width: number;
  height: number;
};

export type Position = {
  x: number;
  y: number;
};
