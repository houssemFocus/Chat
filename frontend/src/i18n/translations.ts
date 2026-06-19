export type Language = 'en' | 'fr';

export interface Translations {
  // Settings
  settings: string;
  appearance: string;
  theme: string;
  dark: string;
  light: string;
  chooseColorScheme: string;
  language: string;
  interfaceLanguage: string;
  chooseLanguage: string;
  responseCreativity: string;
  temperature: string;
  precise: string;
  focused: string;
  balanced: string;
  creative: string;
  inventive: string;
  temperatureHint: string;
  modelSelection: string;
  refresh: string;
  searchModels: string;
  modelsAvailable: string;
  showingModels: string;
  loadingModels: string;
  noModelsAvailable: string;
  noModelsMatching: string;
  vision: string;
  cancel: string;
  saveSettings: string;
  logout: string;
  confirmLogout: string;
  logoutMessage: string;
  registrationTokens: string;
  users: string;
  general: string;
  reasoning: string;
  enableReasoning: string;
  enableReasoningHint: string;
  enabled: string;
  disabled: string;

  // Sidebar
  newChat: string;
  newTemporaryChat: string;
  conversations: string;
  deleteConversation: string;
  deleteConversationMessage: string;
  delete: string;
  noConversationsYet: string;
  clickNewChatToStart: string;
  myFiles: string;

  shareConversation: string;
  shareLinkCopied: string;
  share: string;
  today: string;
  yesterday: string;
  daysAgo: string;
  renameConversation: string;

  // Chat
  typeMessage: string;
  send: string;
  thinking: string;
  webSearch: string;
  webSearchEnabled: string;
  webSearchDisabled: string;
  webSearchManagedByAgent: string;
  agenticMode: string;
  agenticModeEnabled: string;
  agenticModeDisabled: string;
  agenticModeComingSoon: string;
  enhancePrompt: string;
  enhancingPrompt: string;
  stopGeneration: string;
  dropFilesHere: string;
  imagesPdfsSupported: string;
  summary: string;
  generatingSummary: string;
  insertIntoMessage: string;
  copyToClipboard: string;
  copyMessage: string;
  copied: string;
  copy: string;
  saveAs: string;
  saveAsPdf: string;
  saveAsDoc: string;
  you: string;
  assistant: string;
  welcomeToChat: string;
  startNewConversation: string;
  noMessagesYet: string;
  startTheConversation: string;
  searchingTheWeb: string;
  agentThinking: string;
  agentWorking: string;
  running: string;
  complete: string;
  goodResponse: string;
  badResponse: string;
  retry: string;

  // Common
  confirm: string;
  yes: string;
  no: string;
  error: string;
  success: string;
  loading: string;
  close: string;
  download: string;
  view: string;

  // LLM Model Display (FocusMind - fixed model)
  llmModel: string;
  currentModel: string;
  serverUrl: string;
  aurahint: string;

  // Admin LLM Configuration
  llmConfiguration: string;
  llmConfigurationDesc: string;
  adminOnlySettings: string;
  tokenUsageAllUsers: string;

  // Vision Models (Admin)
  visionModels: string;
  visionServerUrl: string;
  visionServerUrlHint: string;
  visionApiKey: string;
  visionApiKeyHint: string;
  chatVisionModel: string;
  chatVisionModelHint: string;
  pdfImageModel: string;
  pdfImageModelHint: string;
  saveVisionSettings: string;

  // AD Configuration (Admin)
  adConfiguration: string;
  adConfigurationDesc: string;
  adServerUrl: string;
  adServerUrlHint: string;
  adServerPort: string;
  adServerPortHint: string;
  adUseTls: string;
  adBindDn: string;
  adBindDnHint: string;
  adPassword: string;
  adPasswordHint: string;
  adBaseDn: string;
  adBaseDnHint: string;
  adUserFilter: string;
  adUserFilterHint: string;
  saveAdSettings: string;
  deleteAdSettings: string;
  adSettingsSaved: string;
  adSettingsDeleted: string;
  adAdminUsernames: string;
  adAdminUsernamesHint: string;

  // Embedding Settings (Admin)
  embeddingSettings: string;
  embeddingBaseUrl: string;
  embeddingBaseUrlHint: string;
  embeddingModel: string;
  embeddingModelHint: string;
  embeddingDimension: string;
  embeddingDimensionHint: string;
  saveEmbeddingSettings: string;

  // Global LLM Settings (Admin only - affects all users)
  globalLLMSettings: string;
  globalLLMSettingsDesc: string;
  saveLLMSettings: string;
  savingLLMSettings: string;
  llmSettingsSaved: string;
  globalSettingsWarningTitle: string;
  globalSettingsWarningMessage: string;
  confirmChanges: string;
  affectsAllUsers: string;
  repetitionPenalties: string;
  frequencyPenalty: string;
  frequencyPenaltyHint: string;
  presencePenalty: string;
  presencePenaltyHint: string;
  contextLength: string;
  maxTokens: string;
  maxTokensHint: string;

  // Save settings confirmation
  confirmSaveSettingsTitle: string;
  confirmSaveSettingsMessage: string;
  settingsSavedSuccess: string;

  // File Manager
  allFiles: string;
  discussionFiles: string;
  noGrouping: string;
  groupByType: string;
  groupByDate: string;
  loadingFiles: string;
  noFilesYet: string;
  deleteFile: string;
  deleteFileMessage: string;
  thisWeek: string;
  thisMonth: string;
  older: string;
  pdfDocuments: string;
  wordDocuments: string;
  excelSpreadsheets: string;
  csvFiles: string;
  powerPointPresentations: string;
  textFiles: string;
  images: string;
  otherFiles: string;
  wordDocument: string;
  excelSpreadsheet: string;
  powerPointPresentation: string;
  cannotPreviewWord: string;
  cannotPreviewExcel: string;
  cannotPreviewPowerPoint: string;
  downloadDocument: string;
  downloadSpreadsheet: string;
  downloadPresentation: string;
  downloadToView: string;
  previewNotAvailable: string;
  fileExpired: string;
  fileNotFoundServer: string;
  justNow: string;
  minutesAgo: string;
  hoursAgo: string;

  // File Upload
  attachFiles: string;
  processingImage: string;
  analyzingPdf: string;
  processingDocument: string;
  fileTooLarge: string;
  fileTypeNotSupported: string;
  ragEnabled: string;
  encryptedWith: string;

  // Login
  welcome: string;
  signInWithOrg: string;
  username: string;
  password: string;
  enterUsername: string;
  enterPassword: string;
  signingIn: string;
  signInWithAD: string;
  enterpriseSecurity: string;
  pleaseEnterCredentials: string;
  unlockPowerOfAI: string;
  allModelsInOnePlace: string;
  yourDataStaysYours: string;
  onPremise: string;
  openSourcePower: string;
  stateOfTheArt: string;
  lightningFast: string;
  instantResponses: string;

  // Tokens
  tokens: string;
  inputTokens: string;
  outputTokens: string;
  totalTokens: string;

  // Mini Verse - Sidebar
  miniVerses: string;
  createMiniVerse: string;
  deleteMiniVerse: string;
  deleteMiniVerseMessage: string;
  shareMiniVerse: string;
  makePrivate: string;
  shareMiniVerseQuestion: string;
  makePrivateQuestion: string;
  miniVerseShared: string;
  miniVersePrivate: string;
  noMiniVersesYet: string;
  createFirstMiniVerse: string;
  newChatTooltip: string;
  settingsTooltip: string;
  deleteTooltip: string;
  shareTooltip: string;
  sharedTooltip: string;
  favoriteTooltip: string;
  removeFromFavorites: string;
  addToFavorites: string;
  expandConversations: string;
  collapseConversations: string;
  clickToStartChatting: string;
  miniVerseDeleted: string;
  failedToDeleteMiniVerse: string;
  failedToUpdateSharing: string;
  addedToFavorites: string;
  removedFromFavorites: string;
  failedToUpdateFavorite: string;
  shareLinkCopiedMiniVerse: string;
  failedToShareConversation: string;
  conversationDeleted: string;
  failedToDeleteConversation: string;
  deleteConversationTitle: string;
  deleteConversationMiniVerseMessage: string;
  shareConversationTooltip: string;
  copyShareLink: string;
  deleteConversationTooltip: string;
  sharedByUser: string;
  docs: string;
  byOwner: string;

  // Mini Verse - Chat
  selectMiniVerse: string;
  chooseMiniVerseFromSidebar: string;
  welcomeTo: string;
  askAboutKnowledgeBase: string;
  indexedKnowledgeBase: string;
  items: string;
  documentsCount: string;
  urlsCount: string;
  chunks: string;
  uploadDocToStart: string;
  addUrlToStart: string;
  knowledgeBaseReady: string;
  askQuestionBelow: string;
  generatingResponse: string;
  enhancedPrompt: string;
  useEnhanced: string;
  keepOriginal: string;
  askAboutDocuments: string;
  enhancePromptTooltip: string;
  sendMessageTooltip: string;

  // Mini Verse - Settings/Editor
  createMiniVerseTitle: string;
  editMiniVerse: string;
  whatTypeMiniVerse: string;
  // Preset card translations
  documentQATitle: string;
  documentQADescription: string;
  documentQAContentLabel: string;
  documentQAContentDescription: string;
  urlQATitle: string;
  urlQADescription: string;
  urlQAContentLabel: string;
  urlQAContentDescription: string;
  customTitle: string;
  customDescription: string;
  customContentLabel: string;
  customContentDescription: string;
  typeStep: string;
  uploadStep: string;
  addUrlStep: string;
  detailsStep: string;
  knowledgeStep: string;
  testStep: string;
  contentStep: string;
  configureStep: string;
  uploadDocuments: string;
  dragDropOrClick: string;
  addMoreOrContinue: string;
  readyToUpload: string;
  dropFilesHereMiniVerse: string;
  addMoreFiles: string;
  orClickToBrowse: string;
  supportedFileTypes: string;
  continueButton: string;
  addUrls: string;
  enterUrlsToIndex: string;
  addMoreUrlsOrContinue: string;
  readyToIndex: string;
  nameLabel: string;
  iconLabel: string;
  colorLabel: string;
  descriptionLabel: string;
  systemPromptLabel: string;
  featuresLabel: string;
  enableWebSearch: string;
  webSearchHint: string;
  enableAgenticMode: string;
  agenticModeHint: string;
  documentsToUpload: string;
  urlsToIndex: string;
  configureYourMiniVerse: string;
  customizeSettings: string;
  basicInformation: string;
  miniVerseName: string;
  briefDescription: string;
  defineAiBehavior: string;
  youAreHelpfulAssistant: string;
  enhancePromptButton: string;
  enhancing: string;
  webSearchFeature: string;
  allowAiWebSearch: string;
  documentsSection: string;
  addMoreDocsToKnowledge: string;
  uploadButton: string;
  noDocsUploadedYet: string;
  urlsSection: string;
  addMoreUrlsToKnowledge: string;
  addButton: string;
  noUrlsAddedYet: string;
  testYourMiniVerse: string;
  tryItOut: string;
  askAQuestion: string;
  noContext: string;
  testPlaceholder: string;
  systemPromptSection: string;
  testAndRefine: string;
  testsUseDocContext: string;
  docsIndexedAfterFinish: string;
  adjustPromptHint: string;
  testYourConfig: string;
  enterQuestionToTest: string;
  response: string;
  backButton: string;
  nextButton: string;
  finishButton: string;
  saveChanges: string;
  loadingMiniVerseData: string;
  miniVerseUpdated: string;
  miniVerseCreated: string;
  failedToUpdateMiniVerse: string;
  failedToCreateMiniVerse: string;
  nameRequired: string;
  pleaseSelectPreset: string;
  documentUploaded: string;
  failedToUploadDocument: string;
  documentDeleted: string;
  failedToDeleteDocument: string;
  urlAddedIndexed: string;
  failedToAddUrl: string;
  urlRemoved: string;
  failedToRemoveUrl: string;
  urlContentRefreshed: string;
  failedToRefreshUrl: string;
  pleaseEnterValidUrl: string;
  urlAlreadyAdded: string;
  testFailed: string;
  filesAdded: string;
  fileAdded: string;
  fileRemoved: string;
  urlAdded: string;
  pleaseEnterTestQuestion: string;
  uploadSupportedTypes: string;
  docCapabilityDocs: string;
  docCapabilityUrls: string;
  docCapabilityWeb: string;
  docCapabilityAgentic: string;
  docUploadNotAvailable: string;
  urlIndexingNotAvailable: string;
  chooseCustomForAllFeatures: string;
  customModeInfo: string;
  // Additional Mini Verse keys
  miniVerseCreatedWithErrors: string;
  urlAddedAndIndexed: string;
  stepType: string;
  stepUpload: string;
  stepAddUrl: string;
  stepDetails: string;
  stepKnowledge: string;
  stepTest: string;
  nameIsRequired: string;
  noMiniVerseToSave: string;
  filesUploaded: string;
  failedToUploadFiles: string;
  dragDropOrClickToUpload: string;
  dragDropFilesHere: string;
  continue: string;
  name: string;
  icon: string;
  color: string;
  description: string;
  systemPrompt: string;
  features: string;
  myMiniVerse: string;
  whatIsMiniVerseFor: string;
  customInstructions: string;
  agenticHint: string;
  agenticFeature: string;
  featuresOnlyInCustomMode: string;
  // More Mini Verse Settings keys
  upload: string;
  add: string;
  noDocsAddedYet: string;
  testRefinePrompt: string;
  testDescription: string;
  testsUseDocContextShort: string;
  docsIndexedAfterFinishShort: string;
  adjustPromptHintShort: string;
  testPlaceholderShort: string;
  testHint: string;
  noContextIndicator: string;
  chunksIndicator: string;
  refreshContentTooltip: string;
  back: string;
  next: string;
  finish: string;
  editMiniVerseTitle: string;
  loadingMiniVerseDataShort: string;
  // Additional Mini Verse Editor keys
  dragDropOrClickUpload: string;
  supportsFileTypes: string;
  webSearchCustomModeOnly: string;
  miniVerseSharedStatusUpdated: string;
  allUsers: string;
  allUsersDesc: string;
  selectedUsers: string;
  selectedUsersDesc: string;
  privateDesc: string;
  searchUsers: string;
  noUsersFound: string;
  save: string;
  private: string;
}

export const translations: Record<Language, Translations> = {
  en: {
    // Settings
    settings: 'Settings',
    appearance: 'Appearance',
    theme: 'Theme',
    dark: 'Dark',
    light: 'Light',
    chooseColorScheme: 'Choose your preferred color scheme',
    language: 'Language',
    interfaceLanguage: 'Interface Language',
    chooseLanguage: 'Choose your preferred language',
    responseCreativity: 'Response Creativity',
    temperature: 'Temperature',
    precise: 'Precise',
    focused: 'Focused',
    balanced: 'Balanced',
    creative: 'Creative',
    inventive: 'Inventive',
    temperatureHint: 'Lower values make responses more focused and deterministic, higher values increase creativity and randomness',
    modelSelection: 'Model Selection',
    refresh: 'Refresh',
    searchModels: 'Search models...',
    modelsAvailable: 'models available',
    showingModels: 'Showing',
    loadingModels: 'Loading models...',
    noModelsAvailable: 'No models available',
    noModelsMatching: 'No models matching',
    vision: 'Vision',
    cancel: 'Cancel',
    saveSettings: 'Save Settings',
    logout: 'Logout',
    confirmLogout: 'Logout',
    logoutMessage: 'Are you sure you want to logout?',
    registrationTokens: 'Registration Tokens',
    users: 'Users',
    general: 'General',
    reasoning: 'Reasoning',
    enableReasoning: 'Enable Reasoning',
    enableReasoningHint: 'Enable or disable the thinking/reasoning process for vision models and complex tasks.',
    enabled: 'Enabled',
    disabled: 'Disabled',

    // Sidebar
    newChat: 'New Chat',
    newTemporaryChat: 'New Temporary Chat (not saved)',
    conversations: 'Conversations',
    deleteConversation: 'Delete Conversation',
    deleteConversationMessage: 'Are you sure you want to delete this conversation? This action cannot be undone.',
    delete: 'Delete',
    noConversationsYet: 'No conversations yet',
    clickNewChatToStart: 'Click "New Chat" to start',
    myFiles: 'My Files',

    shareConversation: 'Share conversation',
    shareLinkCopied: 'Share link copied to clipboard!',
    share: 'Share',
    today: 'Today',
    yesterday: 'Yesterday',
    daysAgo: 'days ago',
    renameConversation: 'Rename conversation',

    // Chat
    typeMessage: 'Type your message... (Shift+Enter for new line)',
    send: 'Send',
    thinking: 'Thinking',
    webSearch: 'Web Search',
    webSearchEnabled: 'Web search enabled',
    webSearchDisabled: 'Web search disabled',
    webSearchManagedByAgent: 'Web search managed by agent',
    agenticMode: 'Agentic Mode',
    agenticModeEnabled: 'Agentic mode enabled (AI decides when to search)',
    agenticModeDisabled: 'Agentic mode disabled',
    agenticModeComingSoon: 'Agentic mode - Coming soon in future versions',
    enhancePrompt: 'Enhance this prompt using the selected model',
    enhancingPrompt: 'Enhancing prompt...',
    stopGeneration: 'Stop generation',
    dropFilesHere: 'Drop files here',
    imagesPdfsSupported: 'Images & PDFs supported',
    summary: 'Summary',
    generatingSummary: 'Generating summary...',
    insertIntoMessage: 'Insert into message',
    copyToClipboard: 'Copy to clipboard',
    copyMessage: 'Copy message',
    copied: 'Copied',
    copy: 'Copy',
    saveAs: 'Save response',
    saveAsPdf: 'Save as PDF',
    saveAsDoc: 'Save as DOC',
    you: 'You',
    assistant: 'Assistant',
    welcomeToChat: 'Welcome to FocusMind',
    startNewConversation: 'Start a new conversation to begin chatting',
    noMessagesYet: 'No messages yet',
    startTheConversation: 'Start the conversation!',
    searchingTheWeb: 'Searching the web...',
    agentThinking: 'Agent thinking...',
    agentWorking: 'Agent working...',
    running: 'Running...',
    complete: 'Complete',
    goodResponse: 'Good response',
    badResponse: 'Bad response',
    retry: 'Retry',

    // Common
    confirm: 'Confirm',
    yes: 'Yes',
    no: 'No',
    error: 'Error',
    success: 'Success',
    loading: 'Loading...',
    close: 'Close',
    download: 'Download',
    view: 'View',

    // LLM Model Display (FocusMind - fixed model)
    llmModel: 'LLM Model',
    currentModel: 'Current Model',
    serverUrl: 'Server URL',
    aurahint: 'Using FocusMind Intelligence with fixed Qwen3-32B model. Model cannot be changed.',

    // Admin LLM Configuration
    llmConfiguration: 'LLM Configuration',
    llmConfigurationDesc: 'Configure temperature for all users',
    adminOnlySettings: 'Admin Only Settings',
    tokenUsageAllUsers: 'Token usage for all users',

    // Vision Models (Admin)
    visionModels: 'Vision Models',
    visionServerUrl: 'Vision Server URL',
    visionServerUrlHint: 'URL of the Ollama server for vision models (e.g., http://172.21.29.2:11434)',
    visionApiKey: 'Vision API Key',
    visionApiKeyHint: 'API key for authenticating with the vision Ollama server',
    chatVisionModel: 'Chat Vision Model',
    chatVisionModelHint: 'Model used for processing images uploaded in chat (e.g., qwen3-vl:32b)',
    pdfImageModel: 'PDF Image Description Model',
    pdfImageModelHint: 'Model used for generating descriptions of images in PDFs during RAG indexing (e.g., qwen3-vl:4b)',
    saveVisionSettings: 'Save Vision Settings',

    // AD Configuration (Admin)
    adConfiguration: 'Active Directory / LDAP Configuration',
    adConfigurationDesc: 'Configure connection simply to an AD or LDAP server for user authentication',
    adServerUrl: 'Server URL',
    adServerUrlHint: 'e.g., ldap://10.0.0.1 or ldaps://ad.example.com',
    adServerPort: 'Server Port',
    adServerPortHint: 'Usually 389 for LDAP, 636 for LDAPS',
    adUseTls: 'Use TLS',
    adBindDn: 'Bind DN',
    adBindDnHint: 'Service account DN, e.g., CN=ServiceAccount,OU=Users,DC=example,DC=com or DOMAIN\\User',
    adPassword: 'Password',
    adPasswordHint: 'Service account password. Leave blank to keep existing password.',
    adBaseDn: 'Base DN',
    adBaseDnHint: 'Base path for search, e.g., DC=example,DC=com',
    adUserFilter: 'User Filter',
    adUserFilterHint: 'Filter to find users, must include {username}, e.g., (sAMAccountName={username})',
    saveAdSettings: 'Save Configuration',
    deleteAdSettings: 'Delete Configuration',
    adSettingsSaved: 'AD Configuration saved successfully',
    adSettingsDeleted: 'AD Configuration deleted successfully',
    adAdminUsernames: 'Admin Usernames',
    adAdminUsernamesHint: 'Comma-separated list of AD usernames to be automatically granted admin status (e.g., USER1, USER2)',

    // Embedding Settings (Admin)
    embeddingSettings: 'Embedding Settings',
    embeddingBaseUrl: 'Embedding Server URL',
    embeddingBaseUrlHint: 'URL of the Ollama server for embeddings (e.g., http://172.21.29.2:11434)',
    embeddingModel: 'Embedding Model',
    embeddingModelHint: 'Name of the embedding model to use (e.g., qwen3-embedding:8b)',
    embeddingDimension: 'Embedding Dimension',
    embeddingDimensionHint: 'Dimension of the embedding vectors (must match the model, e.g., 1024)',
    saveEmbeddingSettings: 'Save Embedding Settings',

    // Global LLM Settings (Admin only - affects all users)
    globalLLMSettings: 'Global LLM Settings',
    globalLLMSettingsDesc: 'These settings apply to ALL users of the application',
    saveLLMSettings: 'Save LLM Settings',
    savingLLMSettings: 'Saving...',
    llmSettingsSaved: 'LLM settings saved successfully',
    globalSettingsWarningTitle: 'Global Settings Change',
    globalSettingsWarningMessage: 'This change will affect ALL users of the application. Are you sure you want to proceed?',
    confirmChanges: 'Confirm Changes',
    affectsAllUsers: '⚠️ Changes affect all users',
    repetitionPenalties: 'Repetition Penalties',
    frequencyPenalty: 'Frequency Penalty',
    frequencyPenaltyHint: 'Prevents the model from repeating words. Higher values (e.g., 0.5+) strongly discourage repeating the same phrases.',
    presencePenalty: 'Presence Penalty',
    presencePenaltyHint: 'Encourages the model to introduce new topics. Helps break out of logical loops.',
    contextLength: 'Context & Response Length',
    maxTokens: 'Max Response Tokens',
    maxTokensHint: 'Maximum tokens for AI response. Total context (including history) is up to 32k tokens.',

    // Save settings confirmation
    confirmSaveSettingsTitle: 'Save Settings',
    confirmSaveSettingsMessage: 'Are you sure you want to save these changes?',
    settingsSavedSuccess: 'Settings saved successfully',

    // File Manager
    allFiles: 'All Files',
    discussionFiles: 'Discussion Files',
    noGrouping: 'No Grouping',
    groupByType: 'Group by Type',
    groupByDate: 'Group by Date',
    loadingFiles: 'Loading files...',
    noFilesYet: 'No files uploaded yet',
    deleteFile: 'Delete File',
    deleteFileMessage: 'Are you sure you want to delete this file? This action cannot be undone.',
    thisWeek: 'This Week',
    thisMonth: 'This Month',
    older: 'Older',
    pdfDocuments: 'PDF Documents',
    wordDocuments: 'Word Documents',
    excelSpreadsheets: 'Excel Spreadsheets',
    csvFiles: 'CSV Files',
    powerPointPresentations: 'PowerPoint Presentations',
    textFiles: 'Text Files',
    images: 'Images',
    otherFiles: 'Other Files',
    wordDocument: 'Word Document',
    excelSpreadsheet: 'Excel Spreadsheet',
    powerPointPresentation: 'PowerPoint Presentation',
    cannotPreviewWord: 'Word documents cannot be previewed in the browser. Download the file to view it in Microsoft Word or a compatible application.',
    cannotPreviewExcel: 'Excel spreadsheets cannot be previewed in the browser. Download the file to view it in Microsoft Excel or a compatible application.',
    cannotPreviewPowerPoint: 'PowerPoint presentations cannot be previewed in the browser. Download the file to view it in Microsoft PowerPoint or a compatible application.',
    downloadDocument: 'Download Document',
    downloadSpreadsheet: 'Download Spreadsheet',
    downloadPresentation: 'Download Presentation',
    downloadToView: 'Download to view',
    previewNotAvailable: 'Preview not available for this file type.',
    fileExpired: 'File not found, has expired (24h limit), or has already been downloaded. Please generate it again.',
    fileNotFoundServer: 'File not found on server. It may have been deleted.',
    justNow: 'Just now',
    minutesAgo: 'm ago',
    hoursAgo: 'h ago',

    // File Upload
    attachFiles: 'Attach files (or drag & drop)',
    processingImage: 'Processing image',
    analyzingPdf: 'Analyzing PDF',
    processingDocument: 'Processing document',
    fileTooLarge: 'exceeds maximum size of 50MB',
    fileTypeNotSupported: 'is not supported',
    ragEnabled: 'RAG enabled for this document',
    encryptedWith: 'Encrypted with',

    // Login
    welcome: 'Welcome',
    signInWithOrg: 'Sign in with your organization account',
    username: 'Username',
    password: 'Password',
    enterUsername: 'Enter your AD username',
    enterPassword: 'Enter your password',
    signingIn: 'Signing in...',
    signInWithAD: 'Sign in with AD',
    enterpriseSecurity: 'Enterprise-grade security',
    pleaseEnterCredentials: 'Please enter your username and password',
    unlockPowerOfAI: 'Unlock the Power of AI',
    allModelsInOnePlace: 'All AI models in one place — multimodal, reasoning, fast & secure',
    yourDataStaysYours: 'Your Data Stays Yours',
    onPremise: '100% on-premise — nothing leaves your infrastructure',
    openSourcePower: 'Open Source Power',
    stateOfTheArt: 'State-of-the-art models, fully transparent',
    lightningFast: 'Lightning Fast',
    instantResponses: 'Instant responses, zero waiting',

    // Tokens
    tokens: 'Tokens',
    inputTokens: 'in',
    outputTokens: 'out',
    totalTokens: 'total',

    // Mini Verse - Sidebar
    miniVerses: 'Mini Verses',
    createMiniVerse: 'Create Mini Verse',
    deleteMiniVerse: 'Delete Mini Verse',
    deleteMiniVerseMessage: 'Are you sure you want to delete this Mini Verse? All documents and conversations will be permanently deleted.',
    shareMiniVerse: 'Share Mini Verse',
    makePrivate: 'Make Private',
    shareMiniVerseQuestion: 'Share this Mini Verse with all users?',
    makePrivateQuestion: 'Make this Mini Verse private?',
    miniVerseShared: 'Mini Verse shared with all users',
    miniVersePrivate: 'Mini Verse is now private',
    noMiniVersesYet: 'No Mini Verses yet',
    createFirstMiniVerse: 'Create your first Mini Verse',
    newChatTooltip: 'New Chat',
    settingsTooltip: 'Settings',
    deleteTooltip: 'Delete',
    shareTooltip: 'Click to share with all users',
    sharedTooltip: 'Shared - Click to make private',
    favoriteTooltip: 'Add to favorites',
    removeFromFavorites: 'Remove from favorites',
    addToFavorites: 'Add to favorites',
    expandConversations: 'Expand conversations',
    collapseConversations: 'Collapse conversations',
    clickToStartChatting: 'Click to start chatting with this Mini Verse',
    miniVerseDeleted: 'Mini Verse deleted',
    failedToDeleteMiniVerse: 'Failed to delete Mini Verse',
    failedToUpdateSharing: 'Failed to update sharing settings',
    addedToFavorites: 'Added to favorites',
    removedFromFavorites: 'Removed from favorites',
    failedToUpdateFavorite: 'Failed to update favorite status',
    shareLinkCopiedMiniVerse: 'Share link copied to clipboard!',
    failedToShareConversation: 'Failed to share conversation',
    conversationDeleted: 'Conversation deleted',
    failedToDeleteConversation: 'Failed to delete conversation',
    deleteConversationTitle: 'Delete this conversation?',
    deleteConversationMiniVerseMessage: 'This will permanently delete this conversation and all its messages.',
    shareConversationTooltip: 'Share conversation',
    copyShareLink: 'Copy share link',
    deleteConversationTooltip: 'Delete conversation',
    sharedByUser: 'Shared by',
    docs: 'docs',
    byOwner: 'by',

    // Mini Verse - Chat
    selectMiniVerse: 'Select a Mini Verse',
    chooseMiniVerseFromSidebar: 'Choose a Mini Verse from the sidebar to start chatting',
    welcomeTo: 'Welcome to',
    askAboutKnowledgeBase: 'Ask questions about your knowledge base',
    indexedKnowledgeBase: 'Indexed Knowledge Base',
    items: 'items',
    documentsCount: 'Documents',
    urlsCount: 'URLs',
    chunks: 'chunks',
    uploadDocToStart: 'Upload a PDF or document to get started',
    addUrlToStart: 'Add a URL in settings to get started',
    knowledgeBaseReady: 'Your knowledge base is ready! Ask a question below.',
    askQuestionBelow: 'Ask a question below',
    generatingResponse: 'Generating response...',
    enhancedPrompt: 'Enhanced Prompt',
    useEnhanced: 'Use Enhanced',
    keepOriginal: 'Keep Original',
    askAboutDocuments: 'Ask about your documents...',
    enhancePromptTooltip: 'Enhance prompt with AI',
    sendMessageTooltip: 'Send message',

    // Mini Verse - Settings/Editor
    createMiniVerseTitle: 'Create Mini Verse',
    editMiniVerse: 'Edit Mini Verse',
    whatTypeMiniVerse: 'What type of Mini Verse do you want to create?',
    // Preset card translations
    documentQATitle: 'Document QA',
    documentQADescription: 'Upload documents (PDFs, regulations, manuals) and chat with them',
    documentQAContentLabel: 'Documents',
    documentQAContentDescription: 'Upload PDFs, Word docs, or text files to build your knowledge base.',
    urlQATitle: 'URL QA',
    urlQADescription: 'Add URLs to fetch and index their content for Q&A',
    urlQAContentLabel: 'URLs',
    urlQAContentDescription: 'Add web URLs to fetch and index their content.',
    customTitle: 'Custom',
    customDescription: 'Full control: enable/disable RAG, web search, agentic mode',
    customContentLabel: 'Content',
    customContentDescription: 'Add documents, URLs, or configure advanced features.',
    typeStep: 'Type',
    uploadStep: 'Upload',
    addUrlStep: 'Add URL',
    detailsStep: 'Details',
    knowledgeStep: 'Knowledge',
    testStep: 'Test',
    contentStep: 'Content',
    configureStep: 'Configure',
    uploadDocuments: 'Upload Documents',
    dragDropOrClick: 'Drag & drop files or click to upload documents for your Mini Verse.',
    addMoreOrContinue: 'Add more documents or continue to the next step.',
    readyToUpload: 'Ready to upload',
    dropFilesHereMiniVerse: 'Drop files here',
    addMoreFiles: 'Add more files',
    orClickToBrowse: 'or click to browse',
    supportedFileTypes: 'PDF, TXT, MD, DOC, DOCX',
    continueButton: 'Continue',
    addUrls: 'Add URLs',
    enterUrlsToIndex: 'Enter URLs to fetch and index for your Mini Verse.',
    addMoreUrlsOrContinue: 'Add more URLs or continue to the next step.',
    readyToIndex: 'Ready to index',
    nameLabel: 'Name',
    iconLabel: 'Icon',
    colorLabel: 'Color',
    descriptionLabel: 'Description',
    systemPromptLabel: 'System Prompt',
    featuresLabel: 'Features',
    enableWebSearch: 'Enable Web Search',
    webSearchHint: 'AI can search the web for current information',
    enableAgenticMode: 'Enable Agentic Mode',
    agenticModeHint: 'AI can use tools to complete tasks',
    documentsToUpload: 'Documents to Upload',
    urlsToIndex: 'URLs to Index',
    configureYourMiniVerse: 'Configure Your Mini Verse',
    customizeSettings: 'Customize your Mini Verse settings and appearance',
    basicInformation: 'Basic Information',
    miniVerseName: 'Mini Verse name',
    briefDescription: 'Brief description of what this Mini Verse does',
    defineAiBehavior: 'Define how the AI should behave',
    youAreHelpfulAssistant: 'You are a helpful assistant that...',
    enhancePromptButton: 'Enhance Prompt',
    enhancing: 'Enhancing...',
    webSearchFeature: 'Web Search',
    allowAiWebSearch: 'Allow AI to search the web for current information',
    documentsSection: 'Documents',
    addMoreDocsToKnowledge: 'Add more documents to your knowledge base',
    uploadButton: 'Upload',
    noDocsUploadedYet: 'No documents uploaded yet',
    urlsSection: 'URLs',
    addMoreUrlsToKnowledge: 'Add more URLs to your knowledge base',
    addButton: 'Add',
    noUrlsAddedYet: 'No URLs added yet',
    testYourMiniVerse: 'Test Your Mini Verse',
    tryItOut: 'Try It Out',
    askAQuestion: 'Ask a question...',
    noContext: 'No context',
    testPlaceholder: 'Enter a question and click the play button to test your Mini Verse',
    systemPromptSection: 'System Prompt',
    testAndRefine: 'Test & Refine Your Prompt',
    testsUseDocContext: 'Tests use your actual document context.',
    docsIndexedAfterFinish: 'Documents will be indexed after you click Finish.',
    adjustPromptHint: 'Adjust the prompt to change how the AI responds to questions about your documents.',
    testYourConfig: 'Test Your Configuration',
    enterQuestionToTest: 'Ask a question about your documents...',
    response: 'Response',
    backButton: 'Back',
    nextButton: 'Next',
    finishButton: 'Finish',
    saveChanges: 'Save Changes',
    loadingMiniVerseData: 'Loading Mini Verse data...',
    miniVerseUpdated: 'Mini Verse updated',
    miniVerseCreated: 'Mini Verse created',
    failedToUpdateMiniVerse: 'Failed to update Mini Verse',
    failedToCreateMiniVerse: 'Failed to create Mini Verse',
    nameRequired: 'Name is required',
    pleaseSelectPreset: 'Please select a preset',
    documentUploaded: 'Document uploaded',
    failedToUploadDocument: 'Failed to upload document',
    documentDeleted: 'Document deleted',
    failedToDeleteDocument: 'Failed to delete document',
    urlAddedIndexed: 'URL added and indexed',
    failedToAddUrl: 'Failed to add URL',
    urlRemoved: 'URL removed',
    failedToRemoveUrl: 'Failed to remove URL',
    urlContentRefreshed: 'URL content refreshed',
    failedToRefreshUrl: 'Failed to refresh URL',
    pleaseEnterValidUrl: 'Please enter a valid URL',
    urlAlreadyAdded: 'This URL has already been added',
    testFailed: 'Test failed',
    filesAdded: 'file(s) added',
    fileAdded: 'File added',
    fileRemoved: 'File removed',
    urlAdded: 'URL added',
    pleaseEnterTestQuestion: 'Please enter a test question',
    uploadSupportedTypes: 'Please upload supported file types: PDF, TXT, MD, DOC, DOCX',
    docCapabilityDocs: 'Docs',
    docCapabilityUrls: 'URLs',
    docCapabilityWeb: 'Web',
    docCapabilityAgentic: 'Agentic',
    docUploadNotAvailable: 'Document upload is not available for this Mini Verse type.',
    urlIndexingNotAvailable: 'URL indexing is not available for this Mini Verse type.',
    chooseCustomForAllFeatures: 'Choose Custom mode when creating a Mini Verse to access all features.',
    customModeInfo: 'Additional features are only available in Custom mode.',
    // Additional Mini Verse keys
    miniVerseCreatedWithErrors: 'Mini Verse created with {count} upload error(s)',
    urlAddedAndIndexed: 'URL added and indexed',
    stepType: 'Type',
    stepUpload: 'Upload',
    stepAddUrl: 'Add URL',
    stepDetails: 'Details',
    stepKnowledge: 'Knowledge',
    stepTest: 'Test',
    nameIsRequired: 'Name is required',
    noMiniVerseToSave: 'No Mini Verse to save',
    filesUploaded: 'file(s) uploaded',
    failedToUploadFiles: 'Failed to upload files',
    dragDropOrClickToUpload: 'Drag & drop files or click to upload documents for your Mini Verse.',
    dragDropFilesHere: 'Drag & drop files here',
    continue: 'Continue',
    name: 'Name',
    icon: 'Icon',
    color: 'Color',
    description: 'Description',
    systemPrompt: 'System Prompt',
    features: 'Features',
    myMiniVerse: 'My Mini Verse',
    whatIsMiniVerseFor: 'What is this Mini Verse for?',
    customInstructions: 'Custom instructions for the AI...',
    agenticHint: 'AI can use tools to complete tasks',
    agenticFeature: 'Agentic',
    featuresOnlyInCustomMode: 'Additional features are only available in Custom mode.',
    // More Mini Verse Settings keys
    upload: 'Upload',
    add: 'Add',
    noDocsAddedYet: 'No documents added yet',
    testRefinePrompt: 'Test & Refine Your Prompt',
    testDescription: 'Modify your system prompt and test it to see how your Mini Verse responds.',
    testsUseDocContextShort: 'Tests use your actual document context.',
    docsIndexedAfterFinishShort: 'Documents will be indexed after you click Finish.',
    adjustPromptHintShort: 'Adjust the prompt to change how the AI responds to questions about your documents.',
    testPlaceholderShort: 'Ask a question about your documents...',
    testHint: 'Enter a question and click Test to see how your Mini Verse responds with the current prompt.',
    noContextIndicator: 'No context',
    chunksIndicator: 'chunks',
    refreshContentTooltip: 'Refresh content',
    back: 'Back',
    next: 'Next',
    finish: 'Finish',
    editMiniVerseTitle: 'Edit Mini Verse',
    loadingMiniVerseDataShort: 'Loading Mini Verse data...',
    // Additional Mini Verse Editor keys
    dragDropOrClickUpload: 'Drag & drop files here or click Upload',
    supportsFileTypes: 'Supports: PDF, TXT, MD, DOC, DOCX',
    webSearchCustomModeOnly: 'Web search is only available in Custom mode.',
    miniVerseSharedStatusUpdated: 'Sharing settings updated',
    allUsers: 'All Users',
    allUsersDesc: 'Anyone in the app can see this',
    selectedUsers: 'Selected Users',
    selectedUsersDesc: 'Share with specific people',
    private: 'Private',
    privateDesc: 'Only you can see this',
    searchUsers: 'Search users...',
    noUsersFound: 'No users found',
    save: 'Save',
  },
  fr: {
    // Settings
    settings: 'Paramètres',
    appearance: 'Apparence',
    theme: 'Thème',
    dark: 'Sombre',
    light: 'Clair',
    chooseColorScheme: 'Choisissez votre schéma de couleurs préféré',
    language: 'Langue',
    interfaceLanguage: 'Langue de l\'interface',
    chooseLanguage: 'Choisissez votre langue préférée',
    responseCreativity: 'Créativité des réponses',
    temperature: 'Température',
    precise: 'Précis',
    focused: 'Concentré',
    balanced: 'Équilibré',
    creative: 'Créatif',
    inventive: 'Inventif',
    temperatureHint: 'Les valeurs basses rendent les réponses plus concentrées et déterministes, les valeurs élevées augmentent la créativité',
    modelSelection: 'Sélection du modèle',
    refresh: 'Actualiser',
    searchModels: 'Rechercher des modèles...',
    modelsAvailable: 'modèles disponibles',
    showingModels: 'Affichage de',
    loadingModels: 'Chargement des modèles...',
    noModelsAvailable: 'Aucun modèle disponible',
    noModelsMatching: 'Aucun modèle correspondant à',
    vision: 'Vision',
    cancel: 'Annuler',
    saveSettings: 'Enregistrer',
    logout: 'Déconnexion',
    confirmLogout: 'Déconnexion',
    logoutMessage: 'Êtes-vous sûr de vouloir vous déconnecter ?',
    registrationTokens: 'Jetons d\'inscription',
    users: 'Utilisateurs',
    general: 'Général',
    reasoning: 'Raisonnement',
    enableReasoning: 'Activer le raisonnement',
    enableReasoningHint: 'Activer ou désactiver le processus de réflexion/raisonnement pour les modèles de vision et les tâches complexes.',
    enabled: 'Activé',
    disabled: 'Désactivé',

    // Sidebar
    newChat: 'Nouvelle conversation',
    newTemporaryChat: 'Nouvelle conversation temporaire (non enregistrée)',
    conversations: 'Conversations',
    deleteConversation: 'Supprimer la conversation',
    deleteConversationMessage: 'Êtes-vous sûr de vouloir supprimer cette conversation ? Cette action est irréversible.',
    delete: 'Supprimer',
    noConversationsYet: 'Aucune conversation',
    clickNewChatToStart: 'Cliquez sur "Nouvelle conversation" pour commencer',
    myFiles: 'Mes fichiers',

    shareConversation: 'Partager la conversation',
    shareLinkCopied: 'Lien de partage copié !',
    share: 'Partager',
    today: 'Aujourd\'hui',
    yesterday: 'Hier',
    daysAgo: 'jours',
    renameConversation: 'Renommer la conversation',

    // Chat
    typeMessage: 'Tapez votre message... (Maj+Entrée pour nouvelle ligne)',
    send: 'Envoyer',
    thinking: 'Réflexion',
    webSearch: 'Recherche Web',
    webSearchEnabled: 'Recherche web activée',
    webSearchDisabled: 'Recherche web désactivée',
    webSearchManagedByAgent: 'Recherche web gérée par l\'agent',
    agenticMode: 'Mode Agentique',
    agenticModeEnabled: 'Mode agentique activé (l\'IA décide quand chercher)',
    agenticModeDisabled: 'Mode agentique désactivé',
    agenticModeComingSoon: 'Mode agentique - Bientôt disponible dans les prochaines versions',
    enhancePrompt: 'Améliorer ce prompt avec le modèle sélectionné',
    enhancingPrompt: 'Amélioration du prompt...',
    stopGeneration: 'Arrêter la génération',
    dropFilesHere: 'Déposez les fichiers ici',
    imagesPdfsSupported: 'Images et PDFs supportés',
    summary: 'Résumé',
    generatingSummary: 'Génération du résumé...',
    insertIntoMessage: 'Insérer dans le message',
    copyToClipboard: 'Copier dans le presse-papiers',
    copyMessage: 'Copier le message',
    copied: 'Copié',
    copy: 'Copier',
    saveAs: 'Enregistrer la réponse',
    saveAsPdf: 'Enregistrer en PDF',
    saveAsDoc: 'Enregistrer en DOC',
    you: 'Vous',
    assistant: 'Assistant',
    welcomeToChat: 'Bienvenue sur FocusMind',
    startNewConversation: 'Commencez une nouvelle conversation pour discuter',
    noMessagesYet: 'Aucun message pour l\'instant',
    startTheConversation: 'Commencez la conversation !',
    searchingTheWeb: 'Recherche sur le web...',
    agentThinking: 'L\'agent réfléchit...',
    agentWorking: 'L\'agent travaille...',
    running: 'En cours...',
    complete: 'Terminé',
    goodResponse: 'Bonne réponse',
    badResponse: 'Mauvaise réponse',
    retry: 'Réessayer',

    // Common
    confirm: 'Confirmer',
    yes: 'Oui',
    no: 'Non',
    error: 'Erreur',
    success: 'Succès',
    loading: 'Chargement...',
    close: 'Fermer',
    download: 'Télécharger',
    view: 'Voir',

    // LLM Model Display (FocusMind - fixed model)
    llmModel: 'Modèle LLM',
    currentModel: 'Modèle Actuel',
    serverUrl: 'URL du Serveur',
    aurahint: 'Utilisation de FocusMind Intelligence avec modèle Qwen3-32B fixe. Le modèle ne peut pas être changé.',

    // Admin LLM Configuration
    llmConfiguration: 'Configuration LLM',
    llmConfigurationDesc: 'Configurer la température pour tous les utilisateurs',
    adminOnlySettings: 'Paramètres Administrateur',
    tokenUsageAllUsers: 'Utilisation des tokens pour tous les utilisateurs',

    // Vision Models (Admin)
    visionModels: 'Modèles de Vision',
    visionServerUrl: 'URL du Serveur de Vision',
    visionServerUrlHint: 'URL du serveur Ollama pour les modèles de vision (ex: https://172.21.29.3:11443)',
    visionApiKey: 'Clé API Vision',
    visionApiKeyHint: 'Clé API pour l\'authentification avec le serveur Ollama de vision',
    chatVisionModel: 'Modèle de Vision Chat',
    chatVisionModelHint: 'Modèle utilisé pour traiter les images téléchargées dans le chat (ex: qwen3-vl:32b)',
    pdfImageModel: 'Modèle de Description d\'Images PDF',
    pdfImageModelHint: 'Modèle utilisé pour générer des descriptions d\'images dans les PDFs lors de l\'indexation RAG (ex: qwen3-vl:4b)',
    saveVisionSettings: 'Enregistrer les Paramètres de Vision',

    // AD Configuration (Admin)
    adConfiguration: 'Configuration Active Directory / LDAP',
    adConfigurationDesc: 'Configurer la connexion à un serveur AD ou LDAP pour l\'authentification',
    adServerUrl: 'URL du Serveur',
    adServerUrlHint: 'ex: ldap://10.0.0.1 ou ldaps://ad.example.com',
    adServerPort: 'Port du Serveur',
    adServerPortHint: 'Généralement 389 pour LDAP, 636 pour LDAPS',
    adUseTls: 'Utiliser TLS',
    adBindDn: 'DN de Connexion (Bind DN)',
    adBindDnHint: 'DN du compte de service, ex: CN=Service,OU=Users,DC=example,DC=com ou DOMAINE\\Utilisateur',
    adPassword: 'Mot de Passe',
    adPasswordHint: 'Mot de passe du compte. Laissez vide pour conserver le mot de passe actuel.',
    adBaseDn: 'DN de Base (Base DN)',
    adBaseDnHint: 'Chemin de base pour la recherche, ex: DC=example,DC=com',
    adUserFilter: 'Filtre Utilisateur',
    adUserFilterHint: 'Filtre pour trouver les utilisateurs, doit inclure {username}, ex: (sAMAccountName={username})',
    saveAdSettings: 'Enregistrer la Configuration',
    deleteAdSettings: 'Supprimer la Configuration',
    adSettingsSaved: 'Configuration AD enregistrée avec succès',
    adSettingsDeleted: 'Configuration AD supprimée avec succès',
    adAdminUsernames: 'Noms d\'utilisateurs administrateurs',
    adAdminUsernamesHint: 'Liste de noms d\'utilisateurs AD (séparés par des virgules) qui recevront automatiquement le statut d\'administrateur (ex: USER1, USER2)',

    // Embedding Settings (Admin)
    embeddingSettings: 'Paramètres d\'Embedding',
    embeddingBaseUrl: 'URL du Serveur d\'Embedding',
    embeddingBaseUrlHint: 'URL du serveur Ollama pour les embeddings (ex: http://172.21.29.2:11434)',
    embeddingModel: 'Modèle d\'Embedding',
    embeddingModelHint: 'Nom du modèle d\'embedding à utiliser (ex: qwen3-embedding:8b)',
    embeddingDimension: 'Dimension d\'Embedding',
    embeddingDimensionHint: 'Dimension des vecteurs d\'embedding (doit correspondre au modèle, ex: 1024)',
    saveEmbeddingSettings: 'Enregistrer les Paramètres d\'Embedding',

    // Global LLM Settings (Admin only - affects all users)
    globalLLMSettings: 'Paramètres LLM Globaux',
    globalLLMSettingsDesc: 'Ces paramètres s\'appliquent à TOUS les utilisateurs de l\'application',
    saveLLMSettings: 'Enregistrer les Paramètres LLM',
    savingLLMSettings: 'Enregistrement...',
    llmSettingsSaved: 'Paramètres LLM enregistrés avec succès',
    globalSettingsWarningTitle: 'Modification des Paramètres Globaux',
    globalSettingsWarningMessage: 'Cette modification affectera TOUS les utilisateurs de l\'application. Êtes-vous sûr de vouloir continuer ?',
    confirmChanges: 'Confirmer les Modifications',
    affectsAllUsers: '⚠️ Les modifications affectent tous les utilisateurs',
    repetitionPenalties: 'Pénalités de répétition',
    frequencyPenalty: 'Pénalité de fréquence',
    frequencyPenaltyHint: 'Empêche le modèle de répéter les mots. Des valeurs plus élevées (ex: 0.5+) découragent fortement la répétition des mêmes phrases.',
    presencePenalty: 'Pénalité de présence',
    presencePenaltyHint: 'Encourage le modèle à introduire de nouveaux sujets. Aide à sortir des boucles logiques.',
    contextLength: 'Longueur du contexte et réponse',
    maxTokens: 'Jetons de réponse max',
    maxTokensHint: 'Nombre maximum de jetons pour la réponse IA. Le contexte total (y compris l\'historique) va jusqu\'à 32k jetons.',

    // Save settings confirmation
    confirmSaveSettingsTitle: 'Enregistrer les Paramètres',
    confirmSaveSettingsMessage: 'Êtes-vous sûr de vouloir enregistrer ces modifications ?',
    settingsSavedSuccess: 'Paramètres enregistrés avec succès',

    // File Manager
    allFiles: 'Tous les fichiers',
    discussionFiles: 'Fichiers de discussion',
    noGrouping: 'Sans regroupement',
    groupByType: 'Grouper par type',
    groupByDate: 'Grouper par date',
    loadingFiles: 'Chargement des fichiers...',
    noFilesYet: 'Aucun fichier téléchargé',
    deleteFile: 'Supprimer le fichier',
    deleteFileMessage: 'Êtes-vous sûr de vouloir supprimer ce fichier ? Cette action est irréversible.',
    thisWeek: 'Cette semaine',
    thisMonth: 'Ce mois-ci',
    older: 'Plus ancien',
    pdfDocuments: 'Documents PDF',
    wordDocuments: 'Documents Word',
    excelSpreadsheets: 'Feuilles de calcul Excel',
    csvFiles: 'Fichiers CSV',
    powerPointPresentations: 'Présentations PowerPoint',
    textFiles: 'Fichiers texte',
    images: 'Images',
    otherFiles: 'Autres fichiers',
    wordDocument: 'Document Word',
    excelSpreadsheet: 'Feuille de calcul Excel',
    powerPointPresentation: 'Présentation PowerPoint',
    cannotPreviewWord: 'Les documents Word ne peuvent pas être prévisualisés dans le navigateur. Téléchargez le fichier pour le visualiser dans Microsoft Word ou une application compatible.',
    cannotPreviewExcel: 'Les feuilles de calcul Excel ne peuvent pas être prévisualisées dans le navigateur. Téléchargez le fichier pour le visualiser dans Microsoft Excel ou une application compatible.',
    cannotPreviewPowerPoint: 'Les présentations PowerPoint ne peuvent pas être prévisualisées dans le navigateur. Téléchargez le fichier pour le visualiser dans Microsoft PowerPoint ou une application compatible.',
    downloadDocument: 'Télécharger le document',
    downloadSpreadsheet: 'Télécharger la feuille de calcul',
    downloadPresentation: 'Télécharger la présentation',
    downloadToView: 'Télécharger pour voir',
    previewNotAvailable: 'Aperçu non disponible pour ce type de fichier.',
    fileExpired: 'Fichier introuvable, déjà téléchargé ou expiré (limite de 24h). Veuillez le générer à nouveau.',
    fileNotFoundServer: 'Fichier introuvable sur le serveur. Il a peut-être été supprimé.',
    justNow: 'À l\'instant',
    minutesAgo: 'min',
    hoursAgo: 'h',

    // File Upload
    attachFiles: 'Joindre des fichiers (ou glisser-déposer)',
    processingImage: 'Traitement de l\'image',
    analyzingPdf: 'Analyse du PDF',
    processingDocument: 'Traitement du document',
    fileTooLarge: 'dépasse la taille maximale de 50 Mo',
    fileTypeNotSupported: 'n\'est pas supporté',
    ragEnabled: 'RAG activé pour ce document',
    encryptedWith: 'Chiffré avec',

    // Login
    welcome: 'Bienvenue',
    signInWithOrg: 'Connectez-vous avec votre compte d\'organisation',
    username: 'Nom d\'utilisateur',
    password: 'Mot de passe',
    enterUsername: 'Entrez votre nom d\'utilisateur AD',
    enterPassword: 'Entrez votre mot de passe',
    signingIn: 'Connexion en cours...',
    signInWithAD: 'Se connecter avec AD',
    enterpriseSecurity: 'Sécurité de niveau entreprise',
    pleaseEnterCredentials: 'Veuillez entrer votre nom d\'utilisateur et mot de passe',
    unlockPowerOfAI: 'Libérez la puissance de l\'IA',
    allModelsInOnePlace: 'Tous les modèles IA en un seul endroit — multimodal, raisonnement, rapide et sécurisé',
    yourDataStaysYours: 'Vos données restent les vôtres',
    onPremise: '100% sur site — rien ne quitte votre infrastructure',
    openSourcePower: 'Puissance Open Source',
    stateOfTheArt: 'Modèles de pointe, entièrement transparents',
    lightningFast: 'Ultra rapide',
    instantResponses: 'Réponses instantanées, zéro attente',

    // Tokens
    tokens: 'Tokens',
    inputTokens: 'entrée',
    outputTokens: 'sortie',
    totalTokens: 'total',

    // Mini Verse - Sidebar
    miniVerses: 'Mini Verses',
    createMiniVerse: 'Créer un Mini Verse',
    deleteMiniVerse: 'Supprimer le Mini Verse',
    deleteMiniVerseMessage: 'Êtes-vous sûr de vouloir supprimer ce Mini Verse ? Tous les documents et conversations seront supprimés définitivement.',
    shareMiniVerse: 'Partager le Mini Verse',
    makePrivate: 'Rendre privé',
    shareMiniVerseQuestion: 'Partager ce Mini Verse avec tous les utilisateurs ?',
    makePrivateQuestion: 'Rendre ce Mini Verse privé ?',
    miniVerseShared: 'Mini Verse partagé avec tous les utilisateurs',
    miniVersePrivate: 'Le Mini Verse est maintenant privé',
    noMiniVersesYet: 'Aucun Mini Verse',
    createFirstMiniVerse: 'Créez votre premier Mini Verse',
    newChatTooltip: 'Nouvelle conversation',
    settingsTooltip: 'Paramètres',
    deleteTooltip: 'Supprimer',
    shareTooltip: 'Cliquez pour partager avec tous les utilisateurs',
    sharedTooltip: 'Partagé - Cliquez pour rendre privé',
    favoriteTooltip: 'Ajouter aux favoris',
    removeFromFavorites: 'Retirer des favoris',
    addToFavorites: 'Ajouter aux favoris',
    expandConversations: 'Développer les conversations',
    collapseConversations: 'Réduire les conversations',
    clickToStartChatting: 'Cliquez pour commencer à discuter avec ce Mini Verse',
    miniVerseDeleted: 'Mini Verse supprimé',
    failedToDeleteMiniVerse: 'Échec de la suppression du Mini Verse',
    failedToUpdateSharing: 'Échec de la mise à jour du partage',
    addedToFavorites: 'Ajouté aux favoris',
    removedFromFavorites: 'Retiré des favoris',
    failedToUpdateFavorite: 'Échec de la mise à jour des favoris',
    shareLinkCopiedMiniVerse: 'Lien de partage copié !',
    failedToShareConversation: 'Échec du partage de la conversation',
    conversationDeleted: 'Conversation supprimée',
    failedToDeleteConversation: 'Échec de la suppression de la conversation',
    deleteConversationTitle: 'Supprimer cette conversation ?',
    deleteConversationMiniVerseMessage: 'Cette action supprimera définitivement cette conversation et tous ses messages.',
    shareConversationTooltip: 'Partager la conversation',
    copyShareLink: 'Copier le lien de partage',
    deleteConversationTooltip: 'Supprimer la conversation',
    sharedByUser: 'Partagé par',
    docs: 'docs',
    byOwner: 'par',

    // Mini Verse - Chat
    selectMiniVerse: 'Sélectionner un Mini Verse',
    chooseMiniVerseFromSidebar: 'Choisissez un Mini Verse dans la barre latérale pour commencer',
    welcomeTo: 'Bienvenue dans',
    askAboutKnowledgeBase: 'Posez des questions sur votre base de connaissances',
    indexedKnowledgeBase: 'Base de connaissances indexée',
    items: 'éléments',
    documentsCount: 'Documents',
    urlsCount: 'URLs',
    chunks: 'fragments',
    uploadDocToStart: 'Téléchargez un PDF ou document pour commencer',
    addUrlToStart: 'Ajoutez une URL dans les paramètres pour commencer',
    knowledgeBaseReady: 'Votre base de connaissances est prête ! Posez une question ci-dessous.',
    askQuestionBelow: 'Posez une question ci-dessous',
    generatingResponse: 'Génération de la réponse...',
    enhancedPrompt: 'Prompt amélioré',
    useEnhanced: 'Utiliser l\'amélioré',
    keepOriginal: 'Garder l\'original',
    askAboutDocuments: 'Posez des questions sur vos documents...',
    enhancePromptTooltip: 'Améliorer le prompt avec l\'IA',
    sendMessageTooltip: 'Envoyer le message',

    // Mini Verse - Settings/Editor
    createMiniVerseTitle: 'Créer un Mini Verse',
    editMiniVerse: 'Modifier le Mini Verse',
    whatTypeMiniVerse: 'Quel type de Mini Verse voulez-vous créer ?',
    // Preset card translations
    documentQATitle: 'QA Documents',
    documentQADescription: 'Téléchargez des documents (PDFs, règlements, manuels) et discutez avec eux',
    documentQAContentLabel: 'Documents',
    documentQAContentDescription: 'Téléchargez des PDFs, documents Word ou fichiers texte pour construire votre base de connaissances.',
    urlQATitle: 'QA URLs',
    urlQADescription: 'Ajoutez des URLs pour récupérer et indexer leur contenu pour Q&R',
    urlQAContentLabel: 'URLs',
    urlQAContentDescription: 'Ajoutez des URLs web pour récupérer et indexer leur contenu.',
    customTitle: 'Personnalisé',
    customDescription: 'Contrôle total : activer/désactiver RAG, recherche web, mode agentique',
    customContentLabel: 'Contenu',
    customContentDescription: 'Ajoutez des documents, URLs ou configurez des fonctionnalités avancées.',
    typeStep: 'Type',
    uploadStep: 'Télécharger',
    addUrlStep: 'Ajouter URL',
    detailsStep: 'Détails',
    knowledgeStep: 'Connaissances',
    testStep: 'Test',
    contentStep: 'Contenu',
    configureStep: 'Configurer',
    uploadDocuments: 'Télécharger des documents',
    dragDropOrClick: 'Glissez-déposez ou cliquez pour télécharger des documents pour votre Mini Verse.',
    addMoreOrContinue: 'Ajoutez plus de documents ou passez à l\'étape suivante.',
    readyToUpload: 'Prêt à télécharger',
    dropFilesHereMiniVerse: 'Déposez les fichiers ici',
    addMoreFiles: 'Ajouter plus de fichiers',
    orClickToBrowse: 'ou cliquez pour parcourir',
    supportedFileTypes: 'PDF, TXT, MD, DOC, DOCX',
    continueButton: 'Continuer',
    addUrls: 'Ajouter des URLs',
    enterUrlsToIndex: 'Entrez les URLs à récupérer et indexer pour votre Mini Verse.',
    addMoreUrlsOrContinue: 'Ajoutez plus d\'URLs ou passez à l\'étape suivante.',
    readyToIndex: 'Prêt à indexer',
    nameLabel: 'Nom',
    iconLabel: 'Icône',
    colorLabel: 'Couleur',
    descriptionLabel: 'Description',
    systemPromptLabel: 'Prompt système',
    featuresLabel: 'Fonctionnalités',
    enableWebSearch: 'Activer la recherche web',
    webSearchHint: 'L\'IA peut rechercher sur le web des informations actuelles',
    enableAgenticMode: 'Activer le mode agentique',
    agenticModeHint: 'L\'IA peut utiliser des outils pour accomplir des tâches',
    documentsToUpload: 'Documents à télécharger',
    urlsToIndex: 'URLs à indexer',
    configureYourMiniVerse: 'Configurer votre Mini Verse',
    customizeSettings: 'Personnalisez les paramètres et l\'apparence de votre Mini Verse',
    basicInformation: 'Informations de base',
    miniVerseName: 'Nom du Mini Verse',
    briefDescription: 'Brève description de ce que fait ce Mini Verse',
    defineAiBehavior: 'Définissez le comportement de l\'IA',
    youAreHelpfulAssistant: 'Vous êtes un assistant utile qui...',
    enhancePromptButton: 'Améliorer le prompt',
    enhancing: 'Amélioration...',
    webSearchFeature: 'Recherche web',
    allowAiWebSearch: 'Permettre à l\'IA de rechercher sur le web des informations actuelles',
    documentsSection: 'Documents',
    addMoreDocsToKnowledge: 'Ajoutez plus de documents à votre base de connaissances',
    uploadButton: 'Télécharger',
    noDocsUploadedYet: 'Aucun document téléchargé',
    urlsSection: 'URLs',
    addMoreUrlsToKnowledge: 'Ajoutez plus d\'URLs à votre base de connaissances',
    addButton: 'Ajouter',
    noUrlsAddedYet: 'Aucune URL ajoutée',
    testYourMiniVerse: 'Tester votre Mini Verse',
    tryItOut: 'Essayez-le',
    askAQuestion: 'Posez une question...',
    noContext: 'Pas de contexte',
    testPlaceholder: 'Entrez une question et cliquez sur le bouton lecture pour tester votre Mini Verse',
    systemPromptSection: 'Prompt système',
    testAndRefine: 'Testez et affinez votre prompt',
    testsUseDocContext: 'Les tests utilisent le contexte réel de vos documents.',
    docsIndexedAfterFinish: 'Les documents seront indexés après avoir cliqué sur Terminer.',
    adjustPromptHint: 'Ajustez le prompt pour modifier la façon dont l\'IA répond aux questions sur vos documents.',
    testYourConfig: 'Tester votre configuration',
    enterQuestionToTest: 'Posez une question sur vos documents...',
    response: 'Réponse',
    backButton: 'Retour',
    nextButton: 'Suivant',
    finishButton: 'Terminer',
    saveChanges: 'Enregistrer',
    loadingMiniVerseData: 'Chargement des données du Mini Verse...',
    miniVerseUpdated: 'Mini Verse mis à jour',
    miniVerseCreated: 'Mini Verse créé',
    failedToUpdateMiniVerse: 'Échec de la mise à jour du Mini Verse',
    failedToCreateMiniVerse: 'Échec de la création du Mini Verse',
    nameRequired: 'Le nom est requis',
    pleaseSelectPreset: 'Veuillez sélectionner un préréglage',
    documentUploaded: 'Document téléchargé',
    failedToUploadDocument: 'Échec du téléchargement du document',
    documentDeleted: 'Document supprimé',
    failedToDeleteDocument: 'Échec de la suppression du document',
    urlAddedIndexed: 'URL ajoutée et indexée',
    failedToAddUrl: 'Échec de l\'ajout de l\'URL',
    urlRemoved: 'URL supprimée',
    failedToRemoveUrl: 'Échec de la suppression de l\'URL',
    urlContentRefreshed: 'Contenu de l\'URL actualisé',
    failedToRefreshUrl: 'Échec de l\'actualisation de l\'URL',
    pleaseEnterValidUrl: 'Veuillez entrer une URL valide',
    urlAlreadyAdded: 'Cette URL a déjà été ajoutée',
    testFailed: 'Échec du test',
    filesAdded: 'fichier(s) ajouté(s)',
    fileAdded: 'Fichier ajouté',
    fileRemoved: 'Fichier supprimé',
    urlAdded: 'URL ajoutée',
    pleaseEnterTestQuestion: 'Veuillez entrer une question de test',
    uploadSupportedTypes: 'Veuillez télécharger des types de fichiers supportés : PDF, TXT, MD, DOC, DOCX',
    docCapabilityDocs: 'Docs',
    docCapabilityUrls: 'URLs',
    docCapabilityWeb: 'Web',
    docCapabilityAgentic: 'Agentique',
    docUploadNotAvailable: 'Le téléchargement de documents n\'est pas disponible pour ce type de Mini Verse.',
    urlIndexingNotAvailable: 'L\'indexation d\'URLs n\'est pas disponible pour ce type de Mini Verse.',
    chooseCustomForAllFeatures: 'Choisissez le mode Personnalisé lors de la création d\'un Mini Verse pour accéder à toutes les fonctionnalités.',
    customModeInfo: 'Les fonctionnalités supplémentaires sont uniquement disponibles en mode Personnalisé.',
    // Additional Mini Verse keys
    miniVerseCreatedWithErrors: 'Mini Verse créé avec {count} erreur(s) de téléchargement',
    urlAddedAndIndexed: 'URL ajoutée et indexée',
    stepType: 'Type',
    stepUpload: 'Télécharger',
    stepAddUrl: 'Ajouter URL',
    stepDetails: 'Détails',
    stepKnowledge: 'Connaissances',
    stepTest: 'Test',
    nameIsRequired: 'Le nom est requis',
    noMiniVerseToSave: 'Aucun Mini Verse à enregistrer',
    filesUploaded: 'fichier(s) téléchargé(s)',
    failedToUploadFiles: 'Échec du téléchargement des fichiers',
    dragDropOrClickToUpload: 'Glissez-déposez des fichiers ou cliquez pour télécharger des documents pour votre Mini Verse.',
    dragDropFilesHere: 'Glissez-déposez des fichiers ici',
    continue: 'Continuer',
    name: 'Nom',
    icon: 'Icône',
    color: 'Couleur',
    description: 'Description',
    systemPrompt: 'Prompt système',
    features: 'Fonctionnalités',
    myMiniVerse: 'Mon Mini Verse',
    whatIsMiniVerseFor: 'À quoi sert ce Mini Verse ?',
    customInstructions: 'Instructions personnalisées pour l\'IA...',
    agenticHint: 'L\'IA peut utiliser des outils pour accomplir des tâches',
    agenticFeature: 'Agentique',
    featuresOnlyInCustomMode: 'Les fonctionnalités supplémentaires sont uniquement disponibles en mode Personnalisé.',
    // More Mini Verse Settings keys
    upload: 'Télécharger',
    add: 'Ajouter',
    noDocsAddedYet: 'Aucun document ajouté',
    testRefinePrompt: 'Tester et affiner votre prompt',
    testDescription: 'Modifiez votre prompt système et testez-le pour voir comment votre Mini Verse répond.',
    testsUseDocContextShort: 'Les tests utilisent le contexte réel de vos documents.',
    docsIndexedAfterFinishShort: 'Les documents seront indexés après avoir cliqué sur Terminer.',
    adjustPromptHintShort: 'Ajustez le prompt pour changer la façon dont l\'IA répond aux questions sur vos documents.',
    testPlaceholderShort: 'Posez une question sur vos documents...',
    testHint: 'Entrez une question et cliquez sur Tester pour voir comment votre Mini Verse répond avec le prompt actuel.',
    noContextIndicator: 'Pas de contexte',
    chunksIndicator: 'fragments',
    refreshContentTooltip: 'Actualiser le contenu',
    back: 'Retour',
    next: 'Suivant',
    finish: 'Terminer',
    editMiniVerseTitle: 'Modifier Mini Verse',
    loadingMiniVerseDataShort: 'Chargement des données du Mini Verse...',
    // Additional Mini Verse Editor keys
    dragDropOrClickUpload: 'Glissez-déposez des fichiers ici ou cliquez sur Télécharger',
    supportsFileTypes: 'Formats supportés : PDF, TXT, MD, DOC, DOCX',
    webSearchCustomModeOnly: 'La recherche web est uniquement disponible en mode Personnalisé.',
    miniVerseSharedStatusUpdated: 'Paramètres de partage mis à jour',
    allUsers: 'Tous les utilisateurs',
    allUsersDesc: 'Tout le monde peut voir ceci',
    selectedUsers: 'Utilisateurs sélectionnés',
    selectedUsersDesc: 'Partager avec des personnes spécifiques',
    private: 'Privé',
    privateDesc: 'Vous seul pouvez voir ceci',
    searchUsers: 'Rechercher des utilisateurs...',
    noUsersFound: 'Aucun utilisateur trouvé',
    save: 'Enregistrer',
  },
};

