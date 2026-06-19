/**
 * Formats a user string (often an email or uid) into a readable name.
 * Extracts the part before '@', replaces '.' with spaces, and capitalizes each word.
 * @param uidOrEmail The user ID or email to format
 */
export const formatNameFromEmail = (uidOrEmail: string): string => {
    if (!uidOrEmail) return '';
    
    // Extract part before @
    const namePart = uidOrEmail.split('@')[0];
    
    // Replace . with space and capitalize each word
    return namePart
        .split('.')
        .map(part => part.charAt(0).toUpperCase() + part.slice(1).toLowerCase())
        .join(' ');
};
