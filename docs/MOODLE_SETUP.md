# JKU Moodle local setup

EinsteinML can request a user token from JKU Moodle's legacy web-service endpoint, then read the current course list, course section names, and assignment names/due dates. The app does not submit or store credentials in the browser. The backend reads the secret file only after you press **Connect Moodle**.

## 1. Create a private secret file outside the repository

Create a JSON file such as `~/.config/einsteinml/moodle-jku.json`:

```json
{
  "username": "your JKU Moodle username",
  "password": "your Moodle password"
}
```

Restrict it to your OS account, for example:

```sh
chmod 700 ~/.config/einsteinml
chmod 600 ~/.config/einsteinml/moodle-jku.json
```

Do not put the password in the repo, chat, or frontend. The `moodle_mobile_app` service is the default; set `MOODLE_SERVICE` if JKU tells you to use another service shortname.

## 2. Point the local backend at that file

Add this path-only setting to the ignored repo `.env` file:

```dotenv
MOODLE_CREDENTIALS_FILE=/home/you/.config/einsteinml/moodle-jku.json
```

Restart `scripts/dev.sh`, open the Map onboarding screen, expand **Secret file setup** if needed, and press **Connect Moodle**. The first call gets a token via `https://moodle.jku.at/login/token.php`; the backend then calls the Moodle REST service over HTTPS. The token exists only in request memory and is not saved.

## What the importer reads

- Current enrolled courses (`core_course_get_enrolled_courses_by_timeline_classification`)
- Course sections (`core_course_get_contents`)
- Assignments and due dates (`mod_assign_get_assignments`)

Imported courses feed the existing map and planner. Topic mapping is a local keyword match against the app's concept list. Enrollment alone does not count as mastery; use the onboarding interview to assess your starting level.

If the token endpoint says the service is disabled, the account cannot use `moodle_mobile_app`, or the API functions are unavailable, the integration will show Moodle's error. It does not fall back to browser cookies or attempt to bypass site settings.
