# Agent Hub

This repository contains the backend code for the Agent Hub project, which allows users to maintain and utilize various AI agents. The project is built using the Django web framework.

## Table of Contents

- [Introduction](#introduction)
- [Prerequisites](#prerequisites)
- [Installation](#installation)
- [Usage](#usage)
- [Code Formatting](#code-formatting)

## Introduction

Agent Hub serves as a platform for users to manage and leverage different AI agents. The system utilizes machine learning models to perform various tasks and allows user to create and schedule workflows via recipes.

## Prerequisites

List of prerequisites and dependencies required to run the project.

- Python 3.10
- Ask a project developer for the env file, a dummy env file is added where the .env file should rest.

## Installation

Follow these steps to install the project locally.

1. Clone this repository.

   ```bash
   git clone https://github.com/C5AILabs/agent_hub.git
   ```

2. Change directory to the project folder.

   ```bash
   cd agent_hub
   ```

3. Create a virtual env and install dependencies.

   ```bash
   pip install -r requirements.txt
   ```

## Usage

Instructions on how to use or run the project after installation.

1. Load static files.

- (need to run the first time ONLY)

  ```bash
  python manage.py collectstatic
  ```

2. If you need to publish changes made to the database model structure, follow these commands:

- Create a migration for the changes made.

  ```bash
  python manage.py makemigrations
  ```

- Apply the changes to the database.

  ```bash
  python manage.py migrate
  ```

3. To run the server.

- Run the development server.

  ```bash
  python manage.py runserver
  ```

- Access the project in a web browser at `http://127.0.0.1:8000/`

4. Important Commands

- To add jobs to your systems crontab

  ```bash
  python manage.py crontab
  ```

- To add new agents that you create

  ```bash
  python manage.py add_agents
  ```

- To add new tools that you create

  ```bash
  python manage.py add_tools
  ```

## Common Issues

TBD

## Code Formatting

1. PEP8 formatting practices have been followed throughout the project to maintain readability and consistency. The `autopep8` formatter is used for the same.

2. The REST software architectural style has been used to design and develop the APIs and their structure. `Django Rest Framework` has been used to implement the same.
