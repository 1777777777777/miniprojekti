*** Settings ***
Resource         resource.robot
Suite Setup      Open And Configure Browser
Suite Teardown   Close Browser
Test Setup       Prepare Source And Destination Folders

*** Test Cases ***
Drag one reference to another folder
    Drag Reference To Folder    Martin08    Seminar
    Folder Should Contain Exactly    Seminar           Martin08
    Folder Should Contain Exactly    Project folder    Gamma94    Fowler99    Thomas19

Drag only the references left selected after deselecting one
    Select Reference    Martin08
    Select Reference    Gamma94
    Select Reference    Fowler99
    Deselect Reference    Gamma94
    Drag Reference To Folder    Fowler99    Seminar
    Folder Should Contain Exactly    Seminar           Martin08    Fowler99
    Folder Should Contain Exactly    Project folder    Gamma94     Thomas19

Move selected references to another folder from the actions menu
    Select Reference    Martin08
    Select Reference    Fowler99
    Move From Reference Menu    Martin08    Seminar
    Folder Should Contain Exactly    Seminar           Martin08    Fowler99
    Folder Should Contain Exactly    Project folder    Gamma94     Thomas19

*** Keywords ***
Prepare Source And Destination Folders
    Reset References
    Go To    ${HOME_URL}/seed_db
    Go To    ${HOME_URL}
    Click    css=#new-folder
    Fill Text    css=#new-folder-form .folder-input    Seminar
    Press Keys    css=#new-folder-form .folder-input    Enter
    Get Text    .active-folder-name    ==    Seminar
    Open Folder    Project folder

Open Folder
    [Arguments]    ${folder}
    Click    [data-folder-name="${folder}"] .folder-link
    Get Text    .active-folder-name    ==    ${folder}

Select Reference
    [Arguments]    ${key}
    Click    .reference:has([aria-label="Actions for ${key}"]) .reference-select[aria-checked="false"]

Deselect Reference
    [Arguments]    ${key}
    Click    .reference:has([aria-label="Actions for ${key}"]) .reference-select[aria-checked="true"]

Drag Reference To Folder
    [Arguments]    ${key}    ${folder}
    Drag And Drop    .reference:has([aria-label="Actions for ${key}"]) .reference-type    [data-folder-name="${folder}"]

Move From Reference Menu
    [Arguments]    ${key}    ${folder}
    Hover    .reference:has([aria-label="Actions for ${key}"])
    Click    [aria-label="Actions for ${key}"]
    Click    button[data-menu-action="move"]
    Click    .action-move-folder[title="${folder}"]

Folder Should Contain Exactly
    [Arguments]    ${folder}    @{keys}
    ${count}=    Get Length    ${keys}
    Get Text    [data-folder-name="${folder}"] .folder-count    ==    (${count})
    Open Folder    ${folder}
    Get Element Count    .reference    ==    ${count}
    FOR    ${key}    IN    @{keys}
        Get Text    .reference-list    *=    \\cite{${key}}
    END
