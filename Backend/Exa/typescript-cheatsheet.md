import Exa from 'exa-js';

// Instantiate the Exa client
const exa = new Exa("YOUR API KEY");

// Basic search (returns contents by default)
const basicResults = await exa.search("This is an Exa query:");

// Search with highlights (recommended for agentic workflows)
const highlightResults = await exa.search("This is an Exa query:", {
highlights: { maxCharacters: 4000 }
});

// Search with date filters
const dateFilteredResults = await exa.search("This is an Exa query:", {
startPublishedDate: "2019-01-01",
endPublishedDate: "2019-01-31"
});

// Search with domain filters
const domainFilteredResults = await exa.search("This is an Exa query:", {
includeDomains: ["www.cnn.com", "www.nytimes.com"]
});

// Search with custom contents options
const customContentsResults = await exa.search("This is an Exa query:", {
text: { includeHtmlTags: true, maxCharacters: 1000 },
highlights: { maxCharacters: 4000, query: "This is the highlight query:" }
});

// Find similar documents
const similarResults = await exa.findSimilar("https://example.com");

// Find similar excluding source domain
const similarExcludingSourceResults = await exa.findSimilar("https://example.com", { excludeSourceDomain: true });

// Find similar with contents
const similarWithContentsResults = await exa.findSimilar("https://example.com", {
text: true,
highlights: { maxCharacters: 4000 }
});

// Get text contents
const textContentsResults = await exa.getContents(["ids"]);

// Get highlights
const highlightsContentsResults = await exa.getContents(["ids"], {
highlights: { maxCharacters: 4000 }
});

// Get contents with contents options
const customGetContentsResults = await exa.getContents(["ids"], {
text: { includeHtmlTags: true, maxCharacters: 1000 },
highlights: { maxCharacters: 4000, query: "This is the highlight query:" }
});

// Get answer to a question with citation contents
const answerWithTextResults = await exa.answer("What is the population of New York City?", {
text: true
});

// Get answer to a question with streaming
for await (const chunk of exa.streamAnswer("What is the population of New York City?")) {
if (chunk.content) {
process.stdout.write(chunk.content);
}
if (chunk.citations) {
console.log("\nCitations:", chunk.citations);
}
}