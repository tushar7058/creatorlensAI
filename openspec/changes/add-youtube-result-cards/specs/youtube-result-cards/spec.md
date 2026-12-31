# Spec Delta

## Purpose

Let researchers evaluate YouTube videos and creators visually while retaining direct source access and privacy controls.

## ADDED Requirements

### Requirement: Responsive attributed cards
The dashboard SHALL render YouTube results in provider order, preserving repeated creators, original titles, attribution, publication and observation dates, direct video and channel links, and available original thumbnails and channel avatars.

#### Scenario: Browsing across devices
- **WHEN** ten results load at 1280, 800 and 375 CSS pixels
- **THEN** the grid shows three, two and one columns respectively without horizontal scrolling, with visible keyboard focus and equivalent pointer and keyboard actions

#### Scenario: Opening a match
- **WHEN** a researcher activates the thumbnail or title
- **THEN** the corresponding YouTube video opens directly and the creator name links to that channel

#### Scenario: Loading and image failure
- **WHEN** results are pending or an image fails
- **THEN** announce loading with decorative skeletons while pending, respect reduced motion, and retain stable card dimensions and working text links on image failure

### Requirement: Optional verified details
The existing search response SHALL preserve required fields and expose optional duration, public video views and likes, visible channel subscriber counts, image URLs and embed eligibility only for matching provider identifiers.

#### Scenario: Partial results
- **WHEN** details arrive out of order, are hidden, malformed, missing or time out
- **THEN** retain every valid base match, show only correctly associated available values, distinguish genuine zero from absent counts and never infer missing statistics

#### Scenario: Bounded external access
- **WHEN** an authorized search returns matches
- **THEN** issue at most one video and one channel details request per search within a shared daily detail budget, with no automatic retries or requests on hover

#### Scenario: No optional access
- **WHEN** search is denied, empty or the detail budget is exhausted
- **THEN** issue no detail requests and preserve the applicable search error, empty state or base results

### Requirement: User-controlled playback and privacy
The application SHALL disclose third-party media loading, use trusted HTTPS media origins, preserve server-only credentials and keep results out of durable storage, AI and analytics pipelines.

#### Scenario: Explicit preview
- **WHEN** a user selects Preview on an eligible match
- **THEN** load one official player for that video without autoplay, expose a keyboard-accessible close action and maintain a direct YouTube link

#### Scenario: Playback unavailable
- **WHEN** embedding is unknown, prohibited, blocked or the viewport cannot fit the player
- **THEN** keep direct playback available and suppress preview when ineligibility is known

#### Scenario: Leaving a preview
- **WHEN** the user closes with Escape or Close, searches again, changes source, navigates away or signs out
- **THEN** destroy the player, discard obsolete responses and restore focus to the preview trigger when it remains visible
