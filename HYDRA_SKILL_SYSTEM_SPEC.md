# HYDRA Skill System Specification (`core/skill_registry.py` + `hydra_skills/`)

* **Discovery**: `SkillRegistry.discover()` scans `hydra_skills/<category>/*.yaml` across all 10 categories (`research`, `mathematics`, `coding`, `debugging`, `security`, `browser`, `documentation`, `data_analysis`, `verification`, `project_management`).
* **Selective Activation**: `activate_for_request(query, intent, max_skills=2)` injects only the top 2 matching skills into the prompt—never loading all skills into every conversation.
* **Schema**: Every skill defines `name`, `description`, `activation_conditions`, `required_inputs`, `instructions`, `available_tools`, `safety_restrictions`, `expected_output`, `verification_procedure`, and `test_cases`.
