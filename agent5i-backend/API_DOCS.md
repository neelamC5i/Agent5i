* NOTE: THIS IS INCOMPLETE, YOU CAN HELP TO FINISH IT


# API Documentation

## Base URL

The base URL for all API endpoints is:

```python
/api/
```

---

### 1. **List Agents by Category**

- **URL**: `/agents`
- **Method**: `GET`
- **Description**: Retrieves a list of agent categories, each containing agents, including their names, descriptions, and input/output parameters.
- **Response**:

  ```json
  [
      {
          "label": "Category Name",
          "description": "Category Description",
          "agents": [
              {
                  "image_url": "signed_url_for_image.png",
                  "name": "Agent Name",
                  "description": "Agent Description",
                  "input_params": {"param1": "description", "param2": "description"},
                  "output_params": {"param1": "description"}
              },
              ...
          ]
      }
  ]
  ```

- **Status Codes**:
  - `200 OK`: On success.

---

### 2. **Execute an Agent**

- **URL**: `/agents/execute`
- **Method**: `POST`
- **Description**: Executes an agent based on the provided input.
- **Request**:

  ```json
  {
      "agent_name": "Agent Name",
      "user_input": "Provide a detailed summary",
      "chat_history": [
          {"from": "user", "message": "User message"},
          {"from": "ai", "message": "AI message"}
      ],
      "file": <image-file>
  }
  ```

- **Response**:

  ```json
  {
    "ai_reply": "Result of the agent's execution"
  }
  ```

- **Status Codes**:
  - `200 OK`: On success.
  - `400 Bad Request`: If required parameters are missing.
  - `500 Internal Server Error`: On server-side failure.

---

### 3. **List All Recipes**

- **URL**: `/recipes`
- **Method**: `GET`
- **Description**: Retrieves a list of all available recipes, including their workflows and associated agent images.
- **Response**:

  ```json
  [
      {
          "id": 1,
          "name": "Recipe Name",
          "description": "Recipe Description",
          "workflow": [
              {
                  "agent_name": "Agent 1",
                  "image_url": "signed_url_for_image.png"
              },
              ...
          ]
      },
      ...
  ]
  ```

- **Status Codes**:
  - `200 OK`: On success.

---

### 4. **Execute a Recipe**

- **URL**: `/recipes/execute`
- **Method**: `POST`
- **Description**: Executes a recipe workflow using the provided recipe ID.

- **Request**:

  ```json
  {
    "id": "Recipe ID"
  }
  ```

- **Response**:

  ```json
  {
    "execution": "success",
    "result": "Result of the workflow execution"
  }
  ```

- **Status Codes**:
  - `200 OK`: On success.
  - `400 Bad Request`: If `id` is missing.
  - `404 Not Found`: If the recipe with the provided ID doesn't exist.

---

### 5. **Create a Recipe**

- **URL**: `/recipes/create`
- **Method**: `POST`
- **Description**: Creates a new recipe based on user input.

- **Request**:

  ```json
  {
      "name": "Recipe Name",
      "description": "Recipe Description",
      "workflow": [ ... ],
      "author": <user-id>  // This is automatically populated from the authenticated user
  }
  ```

- **Response**:

  ```json
  {
      "id": "new_recipe_id",
      "name": "Recipe Name",
      "description": "Recipe Description",
      ...
  }
  ```

- **Status Codes**:
  - `201 Created`: On successful creation.
  - `400 Bad Request`: If input validation fails.

---

### 6. **List Tools**

- **URL**: `/tools`
- **Method**: `GET`
- **Description**: Retrieves a list of available tools.
- **Response**:

  ```json
  [
      {
          "id": 1,
          "name": "Tool Name",
          "description": "Tool Description",
          "image_url": "signed_url_for_image.png"
      },
      ...
  ]
  ```

- **Status Codes**:
  - `200 OK`: On success.

---
