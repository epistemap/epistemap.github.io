# Epistemap

**Find researchers who share your interests, across disciplines and universities.**

Epistemap draws a map of the people who publish on a topic and joins those whose wider research
interests overlap. It compares what people publish on and nothing else: not their department,
their discipline or their employer. That is how it can point you to someone in another faculty,
or another country, who works on the things you do.

**[Open Epistemap](https://epistemap.github.io)**. It is free, needs no account, and runs on open
data from [OpenAlex](https://openalex.org), a free catalogue of the world's research.

This page explains how to use Epistemap, how to read a map, how a map is made, and what a map
cannot tell you.

- [What it is for](#what-it-is-for)
- [How to use it](#how-to-use-it)
- [How to read a map](#how-to-read-a-map)
- [How a map is made](#how-a-map-is-made)
- [Across disciplines and universities](#across-disciplines-and-universities)
- [What to keep in mind](#what-to-keep-in-mind)
- [Data and privacy](#data-and-privacy)
- [For developers](#for-developers)

## What it is for

- **Finding people.** Who works on this topic at my university? Who, anywhere, is closest to
  what I do?
- **Looking beyond your own department.** People in other fields who study the same questions
  are easy to miss, because they publish in other journals and go to other conferences.
- **Getting to know a field.** A map shows the main groups working on a topic and what sets each
  group apart, which helps a new student or someone arriving from another discipline.

## How to use it

1. **Choose a topic.** Type a research area or a keyword, such as “fake news”, and pick from the
   suggestions. The topics are OpenAlex's list of about 4,500 research areas, for example
   *Misinformation and Its Impacts*. You can add up to 10. The map then covers people who work
   on any of them.
2. **Add institutions if you want to.** Add one or more universities or institutes to see only
   their researchers. Leave the field empty to look worldwide.
3. **Select Build map.**

Once the map is on screen:

- **Point at a dot** to see who it is, or **at a line** to see what two people have in common.
  On a touch screen, tap a line instead.
- **Select a dot** to highlight that person and everyone they are connected to. Their closest
  matches are listed under the map, most similar first, with a link to the person's OpenAlex
  page, which lists their publications. Select a name in the list to move on to that person.
- **Find a researcher** by typing a name in the box above the map.
- **Go back to the full map** by deleting the name, selecting **Clear**, or clicking an empty
  part of the map.
- **Select a group** in the legend under the map to highlight it.
- **Researchers** and **Connections** hold the same information as tables. You can search and
  sort them, and download them as CSV files.
- **Share** gives a link that opens the same map.

Everything also works from the keyboard. Tab reaches the map, the arrow keys move between
researchers, Enter selects one, and `+`, `-` and `0` zoom in, zoom out and fit the map to the
view.

## How to read a map

| You see | It means |
| --- | --- |
| A dot | One researcher. Larger dots have more publications on your topics. |
| A line | Two researchers whose interests are similar, apart from the topics you chose. It does not mean they have worked together. |
| A colour | A group of researchers whose interests are close to one another. The legend names each group by the two interests that most set it apart. The four largest groups have a colour and the smaller ones are grey. |
| Position | Connected researchers are drawn near each other. Left, right, up and down have no meaning of their own. |
| Similarity | A score from 0 (nothing in common) to 1 (the same interests). |
| Shared interests | The topics or fields, up to three, that two people have most in common. |

## How a map is made

Each step is described in plain words first. The technical name follows in brackets for readers
who want to look it up.

1. **Who is on the map.** Epistemap asks OpenAlex for authors who have at least one of your
   topics among the main topics of their profile. If you chose institutions, it keeps authors
   whose latest known institution is one of them or a part of one, such as a university's
   hospital or research institute. It then keeps the authors with at least two publications on
   your topics, and of those, the 150 with the most.
2. **What each person's interests are.** OpenAlex lists every author's main topics, with the
   number of publications on each. Epistemap sets aside the topics you chose, since everyone on
   the map has those, and uses the rest as the person's profile. Each topic also counts at half
   weight towards its broader field (a *subfield* in OpenAlex), so two people who work on
   neighbouring topics in the same field still register as related.
3. **How similar two people are.** Two profiles are compared to give a score from 0 to 1. An
   interest that few people on the map have counts for more than a common one, and an interest
   that everyone has counts for nothing (TF-IDF weighting and cosine similarity).
4. **Which lines are drawn.** Each person is joined to the five people most similar to them, as
   long as the score is at least 0.15. A line is drawn when either of the two picks the other,
   so a person can have more than five lines. People who end up with no line are left off the
   map.
5. **Groups.** The map is divided into groups of people who are more connected to each other
   than to everyone else (Louvain community detection). Each group is named by the two topics
   or fields that are most typical of it.
6. **Layout.** Connected people pull towards each other and everyone else pushes apart
   (ForceAtlas2). The same data always gives the same picture.

The settings are the same for every map.

| Setting | Value |
| --- | --- |
| Topics in one map | up to 10 |
| Institutions in one map | up to 100 |
| Fewest publications on your topics | 2 |
| Researchers on one map | up to 150 |
| Connections each person picks | 5 |
| Weakest similarity drawn as a line | 0.15 |

For a map with institutions, Epistemap reads at most 1,000 author profiles, starting with the
authors who have the most publications overall. For a worldwide map, it starts from the 200
authors with the most publications on your topics.

## Across disciplines and universities

Epistemap never looks at a department, a faculty or an employer when it draws a line. It only
compares what people publish on. Two things follow.

- **On a map of one university**, lines cross faculties. Everyone on the map publishes on your
  topic, whatever their home discipline, and a line joins any two of them whose other interests
  overlap.
- **On a worldwide map, or a map of several institutions**, lines cross universities and
  countries in the same way. The list of closest matches names each person's institution.

Groups are a good place to look. A topic that several disciplines study often splits into
groups with different backgrounds, and the lines that run between two groups show where they
meet.

Epistemap does not label anyone's discipline, measure how interdisciplinary a person is, or
know who has worked with whom. People in the same broad field are also somewhat more likely to
be joined, because the field of each topic counts as well (step 2 above).

## What to keep in mind

- **A line is not a collaboration.** It says that two people have similar interests. To see
  whether they have published together, look at their OpenAlex pages.
- **A map is a sample.** It shows up to 150 people, those with the most publications on your
  topics first. Researchers early in their career, or with only a little work on the topic, are
  less likely to appear.
- **Topics are assigned by software.** OpenAlex sorts every publication into topics
  automatically. A new or very specialised area can be covered poorly, and new work can take
  time to show among a person's main topics.
- **Author profiles can be wrong.** OpenAlex groups publications into author profiles
  automatically. One person's work can be split across two profiles or mixed with a namesake's.
- **Institutions can be out of date.** The institution shown is the one on a person's most
  recent publications, so a recent move may not show yet.
- **Maps change.** OpenAlex is updated all the time, and Epistemap keeps the result of a
  selection for up to a week. A shared link opens the same selection, and the map it shows can
  differ a little from the one you saw.

### Why someone may be missing

- They have fewer than two publications on the chosen topics, or the topic is not among the main
  topics of their OpenAlex profile.
- More than 150 people qualify and they are not among those with the most publications on the
  topics.
- Nobody on the map is similar enough to be joined to them.
- Their work is split across more than one OpenAlex profile, or their institution in OpenAlex
  is out of date.

## Data and privacy

All data comes from [OpenAlex](https://openalex.org), which publishes it under a CC0 public
domain dedication. Epistemap shows names, institutions, publication counts, group names and
links to OpenAlex pages. It has no accounts.

- The [privacy notice](https://epistemap.github.io/privacy.html) describes the researcher and
  visitor information involved.
- To correct your record, [fix your author profile in OpenAlex](https://help.openalex.org/how-to/fixing-authors/).
- To be removed from Epistemap, [open an issue](https://github.com/epistemap/epistemap.github.io/issues).
  Issues are public, so include only your name or the address of your OpenAlex page.

## For developers

Epistemap is open source under the [AGPL-3.0 licence](LICENSE). It is a Python app built with
Streamlit and NetworkX. [DEVELOPMENT.md](DEVELOPMENT.md) explains how to run it on your own
computer, test it, refresh the topic and institution lists, and deploy it. Questions and bug
reports are welcome in the [issues](https://github.com/epistemap/epistemap.github.io/issues).
