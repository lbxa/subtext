import serialized from "../../../artifacts/lexical.model" with { type: "text" };
import { readLexicalModel } from "./lexical";

export const { score, threshold } = readLexicalModel(JSON.parse(serialized));
