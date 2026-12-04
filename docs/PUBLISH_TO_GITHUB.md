# Publishing the full project to GitHub (Windows PowerShell)

Goal: one repository holding Sprints 1-6, while keeping the Sprint 4 submission recoverable.

## 1. Clone your existing repository and protect the Sprint 4 snapshot
```powershell
cd $HOME\Desktop
git clone https://github.com/sakshimane066-create/Nifty100-sprint4.git nifty100-repo
cd nifty100-repo
git tag sprint4-submission          # marks exactly what was submitted for Sprint 4
git push origin sprint4-submission
```

## 2. Replace the contents with the full project (keep the hidden .git folder!)
1. Extract `nifty100_project.zip` somewhere (for example `Downloads\nifty100`).
2. In File Explorer delete everything inside `nifty100-repo` **except the `.git` folder** (turn on "Hidden items").
3. Copy everything from the extracted `nifty100` folder into `nifty100-repo`.

## 3. Check, commit, push
```powershell
cd $HOME\Desktop\nifty100-repo
python -m pytest -q                 # optional: expect 310 passed
git status                          # review what changed
git add -A
git commit -m "Full project: Sprints 1-6, evaluation guide, deliverables status"
git push origin main
git tag sprint6-final ; git push origin sprint6-final
```

## 4. Optional: rename the repository
GitHub -> repository -> Settings -> General -> Repository name -> `Nifty100-Financial-Intelligence-Platform`.
GitHub redirects the old URL, so the link you already submitted keeps working.

## 5. Visibility
The project document is marked CONFIDENTIAL / INTERNAL USE ONLY and the repository contains the Bluestock source files.
Ask your mentor whether a public repository is acceptable; if not, set it to Private (Settings -> Danger Zone -> Change visibility) and add the evaluator as a collaborator.
