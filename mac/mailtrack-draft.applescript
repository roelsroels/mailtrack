set draftLabels to {}
set draftMetadata to {}

tell application "Mail"
    set windowNames to name of every window
    set draftMessages to every message of drafts mailbox

    repeat with msg in draftMessages
        set msgSubject to subject of msg

        if msgSubject is not missing value and msgSubject is in windowNames then
            set recipientAddresses to address of every to recipient of msg

            if (count of recipientAddresses) > 0 then
                set previousDelimiters to AppleScript's text item delimiters
                set AppleScript's text item delimiters to ", "
                set recipientText to recipientAddresses as text
                set AppleScript's text item delimiters to previousDelimiters

                set draftID to id of msg as text

                set end of draftLabels to (msgSubject & " | " & recipientText & " [" & draftID & "]")
                set end of draftMetadata to {recipientText, msgSubject, draftID}
            end if
        end if
    end repeat
end tell

if (count of draftLabels) = 0 then
    display dialog "No matching saved draft found. Save your message using Command-S first." with title "MailTrack" buttons {"OK"} default button "OK"
    error number -128
end if

set selectedDraft to choose from list draftLabels ¬
    with title "MailTrack" ¬
    with prompt "Select the email to track:" ¬
    default items {item 1 of draftLabels} ¬
    OK button name "Enable tracking" ¬
    cancel button name "Cancel"

if selectedDraft is false then error number -128

repeat with i from 1 to count of draftLabels
    if item i of draftLabels is item 1 of selectedDraft then
        set metadata to item i of draftMetadata
        return (item 3 of metadata) & linefeed & (item 1 of metadata) & linefeed & (item 2 of metadata)
    end if
end repeat

error "Unable to identify selected draft"
