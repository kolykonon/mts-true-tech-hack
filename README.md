# template

Template for task: Репозиторий для работы

## Getting started

To make it easy for you to get started with GitLab, here's a list of recommended next steps.

Already a pro? Just edit this README.md and make it your own. Want to make it easy? [Use the template at the bottom](#editing-this-readme)!

## Add your files

- [ ] [Create](https://docs.gitlab.com/ee/user/project/repository/web_editor.html#create-a-file) or [upload](https://docs.gitlab.com/ee/user/project/repository/web_editor.html#upload-a-file) files
- [ ] [Add files using the command line](https://docs.gitlab.com/ee/gitlab-basics/add-file.html#add-a-file-using-the-command-line) or push an existing Git repository with the following command:

```
cd existing_repo
git remote add origin https://git.truetecharena.ru/tta/true-tech-hack2026-gpthub/template.git
git branch -M main
git push -uf origin main
```

## Integrate with your tools

- [ ] [Set up project integrations](https://git.truetecharena.ru/tta/true-tech-hack2026-gpthub/template/-/settings/integrations)

## Collaborate with your team

- [ ] [Invite team members and collaborators](https://docs.gitlab.com/ee/user/project/members/)
- [ ] [Create a new merge request](https://docs.gitlab.com/ee/user/project/merge_requests/creating_merge_requests.html)
- [ ] [Automatically close issues from merge requests](https://docs.gitlab.com/ee/user/project/issues/managing_issues.html#closing-issues-automatically)
- [ ] [Enable merge request approvals](https://docs.gitlab.com/ee/user/project/merge_requests/approvals/)
- [ ] [Set auto-merge](https://docs.gitlab.com/ee/user/project/merge_requests/merge_when_pipeline_succeeds.html)

## Test and Deploy

Use the built-in continuous integration in GitLab.

- [ ] [Get started with GitLab CI/CD](https://docs.gitlab.com/ee/ci/quick_start/index.html)
- [ ] [Analyze your code for known vulnerabilities with Static Application Security Testing (SAST)](https://docs.gitlab.com/ee/user/application_security/sast/)
- [ ] [Deploy to Kubernetes, Amazon EC2, or Amazon ECS using Auto Deploy](https://docs.gitlab.com/ee/topics/autodevops/requirements.html)
- [ ] [Use pull-based deployments for improved Kubernetes management](https://docs.gitlab.com/ee/user/clusters/agent/)
- [ ] [Set up protected environments](https://docs.gitlab.com/ee/ci/environments/protected_environments.html)

***

# Editing this README

When you're ready to make this README your own, just edit this file and use the handy template below (or feel free to structure it however you want - this is just a starting point!). Thanks to [makeareadme.com](https://www.makeareadme.com/) for this template.

## Suggestions for a good README

Every project is different, so consider which of these sections apply to yours. The sections used in the template are suggestions for most open source projects. Also keep in mind that while a README can be too long and detailed, too long is better than too short. If you think your README is too long, consider utilizing another form of documentation rather than cutting out information.

## Name
Choose a self-explaining name for your project.

## Description
Let people know what your project can do specifically. Provide context and add a link to any reference visitors might be unfamiliar with. A list of Features or a Background subsection can also be added here. If there are alternatives to your project, this is a good place to list differentiating factors.

## Badges
On some READMEs, you may see small images that convey metadata, such as whether or not all the tests are passing for the project. You can use Shields to add some to your README. Many services also have instructions for adding a badge.

## Visuals
Depending on what you are making, it can be a good idea to include screenshots or even a video (you'll frequently see GIFs rather than actual videos). Tools like ttygif can help, but check out Asciinema for a more sophisticated method.

## Installation
Within a particular ecosystem, there may be a common way of installing things, such as using Yarn, NuGet, or Homebrew. However, consider the possibility that whoever is reading your README is a novice and would like more guidance. Listing specific steps helps remove ambiguity and gets people to using your project as quickly as possible. If it only runs in a specific context like a particular programming language version or operating system or has dependencies that have to be installed manually, also add a Requirements subsection.

## Usage
Use examples liberally, and show the expected output if you can. It's helpful to have inline the smallest example of usage that you can demonstrate, while providing links to more sophisticated examples if they are too long to reasonably include in the README.

## Support
Tell people where they can go to for help. It can be any combination of an issue tracker, a chat room, an email address, etc.

## Roadmap
If you have ideas for releases in the future, it is a good idea to list them in the README.

## Contributing
State if you are open to contributions and what your requirements are for accepting them.

For people who want to make changes to your project, it's helpful to have some documentation on how to get started. Perhaps there is a script that they should run or some environment variables that they need to set. Make these steps explicit. These instructions could also be useful to your future self.

You can also document commands to lint the code or run tests. These steps help to ensure high code quality and reduce the likelihood that the changes inadvertently break something. Having instructions for running tests is especially helpful if it requires external setup, such as starting a Selenium server for testing in a browser.

## Authors and acknowledgment
Show your appreciation to those who have contributed to the project.

## License
For open source projects, say how it is licensed.

## Project status
If you have run out of energy or time for your project, put a note at the top of the README saying that development has slowed down or stopped completely. Someone may choose to fork your project or volunteer to step in as a maintainer or owner, allowing your project to keep going. You can also make an explicit request for maintainers.

---

## Local development
Quick steps to run the system locally (copy-paste friendly):

Prerequisites:
- Docker & Docker Compose (or Docker with the Compose plugin)
- A working .env file in the repo root (see next section)

Start services:

```bash
# from repository root
cp .env.example .env            # create .env from example (edit values)
docker compose up -d --build    # build and start all services
```

Stop and clean up:

```bash
docker compose down
```

Useful status & logs:

```bash
docker compose ps
docker compose logs -f pipelines
docker compose logs -f postgres
docker compose logs -f open-webui
```

## Environment variables (.env)
The repo includes an .env.example with the gateway keys. The docker-compose file requires the following variables to be present in your .env (add them if missing):

- PIPELINES_API_KEY: API key used by the Open Web UI to call the pipelines service (string)
- WEBUI_SECRET_KEY: secret key for the Open Web UI (string)
- POSTGRES_PASSWORD: postgres user password (string)
- POSTGRES_DB: postgres database name (string)
- MWS_GPT_KEY: API key for the MWS GPT provider (from .env.example)
- MWS_BASE_URL: Base URL for the MWS GPT API (from .env.example)

Example .env (fill with your values):

```env
PIPELINES_API_KEY=change_me_to_a_secure_value
WEBUI_SECRET_KEY=change_me
POSTGRES_PASSWORD=postgrespw
POSTGRES_DB=pipelines_db
MWS_GPT_KEY=sk-yourkeyhere
MWS_BASE_URL=https://api.gpt.mws.ru/v1
```

> [!warning]
> Never commit real API keys or secrets to the repository. Keep the .env file local and add it to .gitignore.

## Running smoke tests
There is no bundled test runner in this repository. Use the quick smoke checks below to validate the stack is up and responding.

1) Start the stack:

```bash
docker compose up -d --build
```

2) Wait a few seconds for services to initialize then run these quick checks:

- Check services are running:

```bash
docker compose ps
```

- Simple HTTP check against the pipelines service (port 9099):

```bash
# expect an HTTP 200/2xx response; adjust the path if your service exposes a health endpoint
curl -i http://localhost:9099/ || docker compose logs pipelines --tail=200
```

- Check Postgres health via docker-compose healthcheck:

```bash
docker compose ps | grep postgres
# or view logs
docker compose logs -f postgres
```

Optional: run a small script that fails on non-2xx response:

```bash
#!/usr/bin/env bash
set -e
http_code=$(curl -s -o /dev/null -w "%{http_code}" http://localhost:9099/ || true)
if [[ "$http_code" =~ ^2 ]]; then
  echo "pipelines responded OK ($http_code)"
  exit 0
else
  echo "pipelines did not respond correctly (code: $http_code)" >&2
  docker compose logs --no-color --tail=200
  exit 2
fi
```

## Troubleshooting
- "Ports already in use": stop other services using ports 3000, 9099, or 5432 or change mappings in docker-compose.yaml.
- Missing env variables / auth failures: ensure .env contains the required variables listed above.
- Database init errors: check infra/sql/init.sql exists and postgres logs for SQL errors:

```bash
docker compose logs postgres --tail=200
```

- Service not responding: view service logs and restart the failing container:

```bash
docker compose logs pipelines --tail=200
docker compose restart pipelines
```

If you still can't resolve the issue, collect these artifacts and open an issue:
- output of docker compose ps
- docker compose logs --no-color --tail=500 (for each failing service)
- contents of .env (redact secrets)

## Completed todos and verification
- This README update implements the requested run instructions and notes. To mark the task in your tracking DB run:

```sql
UPDATE todos SET status = 'done' WHERE id = 'readme-update';
```

Verification:
- Confirm README.md now contains the sections: "Local development", "Environment variables (.env)", "Running smoke tests", "Troubleshooting".
- Run `git diff` to see the README changes or open the file to visually confirm.

---
