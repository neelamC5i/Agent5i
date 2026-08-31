export type User = {
  id: number;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
};
export type Author = User;
export type Recipe = {
  id: number;
  name: string;
  description: string;
  author: Author;
  created_on: string;
};
export type Notification = {
  id: number;
  receiver: User;
  sender: User;
  recipe: Recipe;
  is_opened: boolean;
  is_approved: boolean;
  request_time: string;
  msg: string;
  type: string;
};
export type ApiResponse = {
  status: string;
  data: Notification[];
};
