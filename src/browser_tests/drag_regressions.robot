*** Settings ***
Resource         ../story_tests/resource.robot
Suite Setup      Open And Configure Browser
Suite Teardown   Close Browser
Test Setup       Reset References

*** Test Cases ***
A second pointer cannot interrupt a reference drag
    Go To  ${HOME_URL}/seed_db
    Go To  ${HOME_URL}
    Hover  .reference >> nth=0 >> .reference-type
    Mouse Button  down
    Hover  h1
    Evaluate JavaScript  .reference >> nth=1 >> .reference-type
    ...    el => {
    ...        for (const type of ['pointerdown', 'pointercancel', 'lostpointercapture']) {
    ...            el.dispatchEvent(new PointerEvent(type, {bubbles: true, pointerId: 42, pointerType: 'touch'}));
    ...        }
    ...    }
    Get Element Count  .reference >> nth=0 >> .drag-source  ==  1
    Mouse Button  up
    Get Element Count  .drag-source  ==  0
    Get Element Count  .reference.dragging  ==  0


Reference selection shortcuts and clearing gestures
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Click  .reference >> nth=0 >> h2
    Get Element Count  .reference.selected  ==  0
    Click With Options  .reference >> nth=0 >> h2  left  Control
    Get Element Count  .reference.selected  ==  1
    Press Keys  body  Escape
    Get Element Count  .reference.selected  ==  0
    Click With Options  .reference >> nth=0 >> h2  left  clickCount=2
    Get Element Count  .reference.selected  ==  1
    Press Keys  body  Escape
    Get Element Count  .reference.selected  ==  0
    Click With Options  .reference >> nth=1 >> h2  left  Shift
    Get Element Count  .reference.selected  ==  1
    Click With Options  .reference >> nth=3 >> h2  left  Shift
    Get Element Count  .reference.selected  ==  3
    Click  h1
    Get Element Count  .reference.selected  ==  0


User can select text starting in a small gap in a reference
    Go To  ${HOME_URL}/seed_db
    Go To  ${HOME_URL}
    Click  .reference >> nth=1 >> .reference-select
    FOR  ${start}  ${end}  ${expected}  IN
    ...    .reference >> nth=0 >> .reference-type        .reference >> nth=0 >> h2                    Clean Code
    ...    .reference.selected >> .metadata dd >> nth=0  .reference.selected >> .metadata dt >> nth=0  Erich Gamma
        ${box}=  Get BoundingBox  ${start}
        ${y}=  Evaluate  $box['y'] + $box['height'] / 2
        ${gap_x}=  Evaluate  $box['x'] + $box['width'] + 2
        Mouse Move  ${gap_x}  ${y}
        Mouse Button  down
        Hover  ${end}
        Mouse Button  up
        ${text}=  Evaluate JavaScript  ${None}  () => window.getSelection().toString()
        Should Contain  ${text}  ${expected}
    END


Dropping after the folder list scrolls uses the folder under the pointer
    Go To  ${HOME_URL}/seed_db
    Go To  ${HOME_URL}
    FOR  ${name}  IN  Seminar  Archive
        Click  css=#new-folder
        Fill Text  css=#new-folder-form .folder-input  ${name}
        Press Keys  css=#new-folder-form .folder-input  Enter
    END
    Click  [data-folder-name="Project folder"] .folder-link
    # Show one folder at a time so scrolling changes the destination without moving the mouse.
    Evaluate JavaScript  css=#folder-list  list => list.style.maxHeight = "32px"
    Hover  .reference >> nth=0 >> .reference-type
    Mouse Button  down
    Hover  [data-folder-name="Archive"]
    Get Text  .drop-target .folder-name  ==  Archive
    Evaluate JavaScript  [data-folder-name="Seminar"]  row => row.scrollIntoView({block: "start"})
    Mouse Button  up
    Get Text  [data-folder-name="Seminar"] .folder-count  ==  (1)
    Get Text  [data-folder-name="Archive"] .folder-count  ==  (0)
