*** Settings ***
Resource  resource.robot
Library   OperatingSystem
Suite Setup      Open And Configure Browser
Suite Teardown   Close Browser
Test Setup       Reset References


*** Test Cases ***

No references displayed when nothing in database
    Go To  ${HOME_URL}
    Get Title  ==  References
    Get Text  h1  ==  0 references
    Get Text  body  *=  No references yet


Book references that are in database are also displayed
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Get Text  h1  ==  4 references
    Get Element Count  .reference  ==  4
    Get Text  body  *=  Clean Code: A Handbook of Agile Software Craftsmanship
    Get Text  body  *=  Robert C. Martin
    Get Text  body  *=  \\cite{Martin08}
    Get Text  body  *=  \\cite{Gamma94}
    Get Text  body  *=  \\cite{Fowler99}
    Get Text  body  *=  \\cite{Thomas19}


User can add a new book reference
    Go To  http://${SERVER}/references/new
    Get Text  label[for="doi"]  ==  DOI (optional)
    Get Property  input[name="doi"]  value  ==  ${EMPTY}
    Fill Text  input[name="key"]  Knuth97
    Fill Text  input[name="author"]  Donald E. Knuth
    Fill Text  input[name="title"]  The Art of Computer Programming
    Fill Text  input[name="year"]  1997
    Fill Text  input[name="publisher"]  Addison-Wesley
    Fill Text  input[name="pages"]  1-10
    Click  button[type="submit"]
    Get Text  h1  ==  1 reference
    Get Text  body  *=  \\cite{Knuth97}
    Get Text  body  *=  The Art of Computer Programming


DOI lookup fills the form and the user can edit before saving
    Go To  http://${SERVER}/references/new
    Mock DOI lookup responses
    Fill Text  input[name="doi"]  10.1103/PhysRevLett.89.037901
    Click  button#doi-search
    Wait Until Keyword Succeeds  15 seconds  200 milliseconds  DOI status should be  Crossref data loaded. Review the fields before saving.
    DOI lookup mock should be used once
    Get Property  input[name="key"]  value  ==  CristinaBena2002
    Get Property  input[name="author"]  value  ==  Cristina Bena and Smitha Vishveshwara and Leon Balents and Matthew P. A. Fisher
    Get Property  input[name="title"]  value  ==  Quantum Entanglement in Carbon Nanotubes
    Get Property  input[name="year"]  value  ==  2002
    Get Property  input[name="journal"]  value  ==  Physical Review Letters
    Get Property  input[name="pages"]  value  ==  ${EMPTY}
    Fill Text  input[name="title"]  Edited title
    Click  button[type="submit"]
    Get Text  h1  ==  1 reference
    Get Text  .reference h2  ==  Edited title
    Get Text  .reference .citation-key  ==  \\cite{CristinaBena2002}


Invalid DOI displays an error on the reference form
    Go To  http://${SERVER}/references/new
    Fill Text  input[name="doi"]  not-a-doi
    Click  button#doi-search
    Wait Until Keyword Succeeds  15 seconds  200 milliseconds  DOI status should be  Enter a valid DOI.


DOI not found in Crossref displays an error on the reference form
    Go To  http://${SERVER}/references/new
    Mock DOI lookup responses
    Fill Text  input[name="doi"]  10.1093/oso/9780198826400.001.0001
    Click  button#doi-search
    Wait Until Keyword Succeeds  15 seconds  200 milliseconds  DOI status should be  DOI was not found in Crossref.
    DOI lookup mock should be used once


User can add a new article reference
    Go To  http://${SERVER}/references/new
    Select Options By  select[name="reference_type"]  value  article
    Fill Text  input[name="key"]  Dijkstra68
    Fill Text  input[name="author"]  Edsger W. Dijkstra
    Fill Text  input[name="title"]  Go To Statement Considered Harmful
    Fill Text  input[name="year"]  1968
    Fill Text  input[name="journal"]  Communications of the ACM
    Fill Text  input[name="pages"]  147-148
    Click  button[type="submit"]
    Get Text  h1  ==  1 reference
    Get Text  .reference .reference-type  ==  ARTICLE
    Get Text  .reference h2  ==  Go To Statement Considered Harmful
    Get Text  .reference .citation-key  ==  \\cite{Dijkstra68}
    Get Text  .reference .metadata  *=  Author
    Get Text  .reference .metadata  *=  Edsger W. Dijkstra
    Get Text  .reference .metadata  *=  Year
    Get Text  .reference .metadata  *=  1968
    Get Text  .reference .metadata  *=  Journal
    Get Text  .reference .metadata  *=  Communications of the ACM
    Get Text  .reference .metadata  *=  Pages
    Get Text  .reference .metadata  *=  147-148


User can edit a reference
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Hover  .reference >> nth=0
    Click  .reference >> nth=0 >> .more-button
    Click  a[data-menu-action="edit"]
    Get Text  h1  ==  Edit book reference
    Get Property  input[name="key"]  value  ==  Martin08
    Fill Text  input[name="title"]  Clean Code (2nd Edition)
    Fill Text  input[name="year"]  2009
    Click  button[type="submit"]
    Get Text  h1  ==  4 references
    Get Text  body  *=  Clean Code (2nd Edition)
    Get Text  body  *=  2009


User can delete a reference
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Hover  .reference >> nth=0
    Click  .reference >> nth=0 >> .more-button
    Click  button[data-menu-action="delete"]
    Click  css=#action-confirm-form button[type="submit"]
    Get Text  h1  ==  3 references
    Get Element Count  .reference  ==  3


User can cancel deleting a reference
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Hover  .reference >> nth=0
    Click  .reference >> nth=0 >> .more-button
    Click  button[data-menu-action="delete"]
    Click  css=#action-confirm-cancel
    Get Text  h1  ==  4 references
    Get Element Count  .reference  ==  4
    Get Text  body  *=  \\cite{Martin08}


User can search references across folders and filter by type
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Click  css=#new-folder
    Fill Text  css=#new-folder-form .folder-input  Seminar
    Press Keys  css=#new-folder-form .folder-input  Enter
    Click  .add-reference
    Select Options By  select[name="reference_type"]  value  article
    Fill Text  input[name="key"]  Dijkstra68
    Fill Text  input[name="author"]  Edsger W. Dijkstra
    Fill Text  input[name="title"]  Go To Statement Considered Harmful
    Fill Text  input[name="year"]  1968
    Fill Text  input[name="journal"]  Communications of the ACM
    Fill Text  input[name="pages"]  147-148
    Click  button[type="submit"]
    Fill Text  input#reference-query  Fowler
    Click  button.search-submit
    Get Text  .active-folder-name  ==  All folders
    Get Text  h1  ==  1 result
    Get Text  body  *=  \\cite{Fowler99}
    Get Text  .reference-folder  ==  📁 Project folder
    Fill Text  input#reference-query  ${EMPTY}
    Select Options By  select#reference-type-filter  value  article
    Click  button.search-submit
    Get Text  h1  ==  1 result
    Get Text  body  *=  \\cite{Dijkstra68}
    Get Text  .reference-folder  ==  📁 Seminar
    Fill Text  input#reference-query  nonexistentterm
    Select Options By  select#reference-type-filter  value  all
    Click  button.search-submit
    Get Text  h1  ==  0 results
    Get Text  body  *=  No references match the current search and filters.


User can import a BibTeX file into the active folder
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    ${content}=  Catenate  SEPARATOR=\n
    ...  @book{Martin08,
    ...    author = {Ada Lovelace},
    ...    title = {Imported from BibTeX},
    ...    year = {2026},
    ...    publisher = {Test Press}
    ...  }
    VAR  &{upload}  name=references.bib  mimeType=application/x-bibtex  buffer=${content}
    Click  button#import-bibtex-trigger
    Upload File By Selector  input#bibtex-file  ${upload}
    Click  .bibtex-import-form button[type="submit"]
    Get Text  .form-status  ==  Imported 1 reference.
    Get Text  h1  ==  5 references
    Get Text  .reference >> nth=4 >> .citation-key  ==  \\cite{Martin08_2}
    Get Text  .reference >> nth=4 >> h2  ==  Imported from BibTeX


User can clear a selected BibTeX file
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    ${content}=  Catenate  SEPARATOR=\n
    ...  @book{ClearFileTest,
    ...    author = {Ada Lovelace},
    ...    title = {File clearing test},
    ...    year = {1843},
    ...    publisher = {Test Press}
    ...  }
    VAR  &{upload}  name=references.bib  mimeType=application/x-bibtex  buffer=${content}
    Click  button#import-bibtex-trigger
    Get Property  button#clear-bibtex-file  hidden  ==  ${TRUE}
    Upload File By Selector  input#bibtex-file  ${upload}
    Get Property  button#clear-bibtex-file  hidden  ==  ${FALSE}
    Click  button#clear-bibtex-file
    Get Property  input#bibtex-file  value  ==  ${EMPTY}
    Get Property  button#clear-bibtex-file  hidden  ==  ${TRUE}


User can import valid BibTeX entries while reporting invalid entries
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    ${content}=  Catenate  SEPARATOR=\n
    ...  @article{RobotImportArticle,
    ...    author = {Grace Hopper},
    ...    title = {A valid imported article},
    ...    year = {2025},
    ...    journal = {Example Journal}
    ...  }
    ...  @article{MissingJournal,
    ...    author = {Ada Lovelace},
    ...    title = {Missing a required field},
    ...    year = {2024}
    ...  }
    ...  @customtype{UnsupportedEntry,
    ...    title = {Unsupported entry type}
    ...  }
    VAR  &{upload}  name=references.bib  mimeType=application/x-bibtex  buffer=${content}
    Click  button#import-bibtex-trigger
    Upload File By Selector  input#bibtex-file  ${upload}
    Click  .bibtex-import-form button[type="submit"]
    Get Text  .form-status  *=  Imported 1 reference. Skipped 2 entries
    Get Text  .form-status  *=  MissingJournal
    Get Text  .form-status  *=  UnsupportedEntry
    Get Text  .reference >> nth=4 >> .citation-key  ==  \\cite{RobotImportArticle}


User can download a BibTeX file for the active folder
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Get Text  a.export-bibtex  ==  Create BibTeX file
    ${dl_promise}=  Promise To Wait For Download
    Click  a.export-bibtex
    ${download}=  Wait For  ${dl_promise}
    Should Be Equal  ${download}[suggestedFilename]  Project folder.bib
    ${content}=  Get File  ${download}[saveAs]
    Should Contain  ${content}  @book{Martin08,
    Should Contain  ${content}  title = {Clean Code: A Handbook of Agile Software Craftsmanship}
    Should Contain  ${content}  @book{Fowler99,


User can select multiple references and delete them
    Go To  http://${SERVER}/seed_db
    Go To  ${HOME_URL}
    Get Text  h1  ==  4 references
    Click  .reference >> nth=0 >> .reference-select
    Click  .reference >> nth=1 >> .reference-select
    Get Element Count  .reference.selected  ==  2
    Hover  .reference >> nth=1
    Click  .reference >> nth=1 >> .more-button
    Get Text  button[data-menu-action="delete"]  ==  Delete 2…
    Click  button[data-menu-action="delete"]
    Get Text  css=#action-confirm-text  *=  2 references
    Click  css=#action-confirm-form button[type="submit"]
    Get Text  h1  ==  2 references
    Get Element Count  .reference  ==  2


*** Keywords ***
DOI status should be
    [Arguments]  ${expected}
    ${status}=  Get Text  css=#doi-status
    Should Be Equal  ${status}  ${expected}

DOI lookup mock should be used once
    ${mocked_requests}=  Evaluate JavaScript    ${None}    () => window.__doiLookupMockCount
    Should Be Equal As Integers  ${mocked_requests}  1

Mock DOI lookup responses
    Evaluate JavaScript    ${None}
    ...    () => {
    ...        const realFetch = window.fetch.bind(window);
    ...        window.__doiLookupMockCount = 0;
    ...        window.fetch = async (input, init) => {
    ...            if (new URL(input, window.location.href).pathname !== "/references/lookup-doi") {
    ...                return realFetch(input, init);
    ...            }
    ...            window.__doiLookupMockCount += 1;
    ...            const doi = JSON.parse(init.body).doi;
    ...            const found = doi === "10.1103/PhysRevLett.89.037901";
    ...            const body = found ? {
    ...                reference_type: "article",
    ...                fields: {
    ...                    key: "CristinaBena2002",
    ...                    author: "Cristina Bena and Smitha Vishveshwara and Leon Balents and Matthew P. A. Fisher",
    ...                    title: "Quantum Entanglement in Carbon Nanotubes",
    ...                    year: "2002",
    ...                    journal: "Physical Review Letters",
    ...                    pages: ""
    ...                }
    ...            } : { error: "DOI was not found in Crossref." };
    ...            return new Response(JSON.stringify(body), {
    ...                status: found ? 200 : 404,
    ...                headers: { "Content-Type": "application/json" }
    ...            });
    ...        };
    ...    }


