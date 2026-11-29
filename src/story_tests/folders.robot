*** Settings ***
Resource  resource.robot
Suite Setup      Open And Configure Browser
Suite Teardown   Close Browser
Test Setup       Reset References


*** Test Cases ***

Sidebar shows existing folders and reference counts
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Get Text  .folder-row.active .folder-name  ==  Project folder
    Get Text  .folder-row.active .folder-count  ==  (4)


User can create a folder with a name
    Go To  ${HOME_URL}
    Click  css=#new-folder
    Fill Text  css=#new-folder-form .folder-input  Thesis
    Press Keys  css=#new-folder-form .folder-input  Enter
    Get Text  .folder-row.active .folder-name  ==  Thesis
    Get Text  .folder-row.active .folder-count  ==  (0)
    Get Text  h1  ==  0 references
    Click  css=#new-folder
    Fill Text  css=#new-folder-form .folder-input  Thesis
    Press Keys  css=#new-folder-form .folder-input  Enter
    Get Text  .folder-row.active .folder-name  ==  Thesis (2)


User can create a folder without giving a name
    Go To  ${HOME_URL}
    Click  css=#new-folder
    Press Keys  css=#new-folder-form .folder-input  Enter
    Get Text  .folder-row.active .folder-name  ==  Project folder
    Click  css=#new-folder
    Press Keys  css=#new-folder-form .folder-input  Enter
    Get Text  .folder-row.active .folder-name  ==  Project folder (2)


User can switch folders and add a reference to the selected folder
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Click  css=#new-folder
    Fill Text  css=#new-folder-form .folder-input  Seminar
    Press Keys  css=#new-folder-form .folder-input  Enter
    Get Text  h1  ==  0 references
    Click  .add-reference
    Get Selected Options  select[name="folder_id"]  label  ==  📁 Seminar
    Fill Text  input[name="key"]  Martin08
    Fill Text  input[name="author"]  Robert C. Martin
    Fill Text  input[name="title"]  Clean Code
    Fill Text  input[name="year"]  2008
    Fill Text  input[name="publisher"]  Prentice Hall
    Click  button[type="submit"]
    Get Text  .folder-row.active .folder-name  ==  Seminar
    Get Text  .folder-row.active .folder-count  ==  (1)
    Get Text  h1  ==  1 reference
    Click  .folder-link >> nth=1
    Get Text  .folder-row.active .folder-name  ==  Project folder
    Get Text  h1  ==  4 references
    Click  .add-reference
    Get Selected Options  select[name="folder_id"]  label  ==  📁 Project folder
    Select Options By  select[name="folder_id"]  label  📁 Seminar
    Fill Text  input[name="key"]  Knuth97
    Fill Text  input[name="author"]  Donald E. Knuth
    Fill Text  input[name="title"]  TAOCP
    Fill Text  input[name="year"]  1997
    Fill Text  input[name="publisher"]  Addison-Wesley
    Click  button[type="submit"]
    Get Text  .folder-row.active .folder-name  ==  Seminar
    Get Text  .folder-row.active .folder-count  ==  (2)
    Get Text  h1  ==  2 references


User can rename a folder
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Hover  .folder-row.active
    Click  .folder-row.active .more-button
    Click  button[data-menu-action="rename"]
    Fill Text  .folder-edit .folder-input  Thesis
    Press Keys  .folder-edit .folder-input  Enter
    Get Text  .folder-row.active .folder-name  ==  Thesis
    Get Text  .active-folder-name  ==  Thesis


Clicking away cancels folder creation and renaming
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Click  css=#new-folder
    Fill Text  css=#new-folder-form .folder-input  Discarded
    Click  h1
    Get Element Count  .folder-row  ==  1
    Get Text  .folder-row.active .folder-name  ==  Project folder
    Hover  .folder-row.active
    Click  .folder-row.active .more-button
    Click  button[data-menu-action="rename"]
    Fill Text  .folder-edit .folder-input  Discarded
    Click  h1
    Get Element Count  .folder-edit  ==  0
    Get Text  .folder-row.active .folder-name  ==  Project folder
    Hover  .folder-row.active
    Click  .folder-row.active .more-button
    Click  button[data-menu-action="rename"]
    Fill Text  .folder-edit .folder-input  Discarded
    Click With Options  h1  button=right
    Get Element Count  .folder-edit  ==  0
    Get Text  .folder-row.active .folder-name  ==  Project folder
    Hover  .folder-row.active
    Click  .folder-row.active .more-button
    Click  button[data-menu-action="rename"]
    Fill Text  .folder-edit .folder-input  Discarded
    Click  .add-reference
    Get Selected Options  select[name="folder_id"]  label  ==  📁 Project folder


User can delete a folder and cancel deleting a folder
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Hover  .folder-row.active
    Click  .folder-row.active .more-button
    Click  button[data-menu-action="delete"]
    Get Text  css=#action-confirm-text  *=  4 references
    Click  css=#action-confirm-cancel
    Get Text  .folder-row.active .folder-name  ==  Project folder
    Hover  .folder-row.active
    Click  .folder-row.active .more-button
    Click  button[data-menu-action="delete"]
    Click  css=#action-confirm-form button[type="submit"]
    Get Element Count  .folder-row  ==  0
    Get Text  h1  ==  0 references


Sidebar width persists across folder navigation and reload
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Focus  .resizer
    Press Keys  .resizer  ArrowRight
    Press Keys  .resizer  ArrowRight
    Get Attribute  .resizer  aria-valuenow  ==  272
    Click  css=#new-folder
    Fill Text  css=#new-folder-form .folder-input  Seminar
    Press Keys  css=#new-folder-form .folder-input  Enter
    Get Attribute  .resizer  aria-valuenow  ==  272
    Click  .folder-link >> nth=1
    Get Attribute  .resizer  aria-valuenow  ==  272
    Evaluate JavaScript  ${None}  () => localStorage.removeItem('folderPanelWidth')
