package com.viitube.proxy;

import android.content.Context;
import fi.iki.elonen.NanoHTTPD;

/**
 * The legacy app asks for http://127.0.0.1:8080/schemas/2007/categories.cat while loading the
 * "categories" screen. It expects an Atom service document (app:categories) whose terms match
 * the categories of the most-popular feed.
 */
public class CategoriesDocumentEndpoint implements Endpoint {

    @Override
    public NanoHTTPD.Response handle(NanoHTTPD.IHTTPSession session, String[] params,
                                     Config config, Context context) {
        StringBuilder xml = new StringBuilder("<?xml version='1.0' encoding='UTF-8'?>")
                .append("<app:categories xmlns:app='http://www.w3.org/2007/app'")
                .append(" xmlns:atom='http://www.w3.org/2005/Atom'")
                .append(" xmlns:yt='http://gdata.youtube.com/schemas/2007'>");
        for (String[] category : MostPopularEndpoint.CATEGORIES) {
            String term = XmlUtil.escape(category[1]);
            xml.append("<atom:category term='").append(term)
                    .append("' label='").append(term)
                    .append("'><yt:browsable regions='US,GB,CA,AU,DE,FR,IT,ES,NL,PL,RU,UA,KZ,BY,BR,MX,AR,JP,KR,IN,ID,TR,SA,EG,ZA,NG'/></atom:category>");
        }
        xml.append("</app:categories>");
        return NanoHTTPD.newFixedLengthResponse(NanoHTTPD.Response.Status.OK,
                "application/xml; charset=utf-8", xml.toString());
    }
}
